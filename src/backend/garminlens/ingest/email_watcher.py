"""
Email/IMAP auto-ingest watcher for GarminLens.

Polls an IMAP mailbox for messages whose subject contains a configurable filter
string, extracts .fit/.zip attachments, and feeds them into IngestPipeline.

Uses only Python stdlib (imaplib, email) — no third-party dependencies.

Configuration lives entirely in config/ingest.yaml#email:
    enabled: true
    imap_host: "imap.gmail.com"
    imap_port: 993
    use_ssl: true
    username: "you@example.com"
    password: "app-password"          # put real value in config/local.yaml
    folder: "INBOX"
    subject_filter: "Garmin"
    poll_interval_seconds: 300
    mark_read_after_ingest: true
    attachment_extensions: [".fit", ".zip"]

See docs/EXTENDING_INTEGRATIONS.md §email-ingest.
"""

from __future__ import annotations

import email
import email.policy
import imaplib
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING

from loguru import logger

if TYPE_CHECKING:
    from garminlens.config.models import EmailIngestConfig
    from garminlens.ingest.pipeline import IngestPipeline


class EmailWatcher:
    """
    IMAP mailbox poller that auto-ingests Garmin .fit and .zip attachments.

    Connects to the configured IMAP server, searches for unread messages
    matching the subject filter, downloads any matching attachments to a temp
    directory, runs them through IngestPipeline, then (optionally) marks the
    messages as read.

    Usage:
        watcher = EmailWatcher(config, pipeline)
        watcher.poll_once()          # single poll cycle
        watcher.watch()              # blocking loop (use in daemon thread)
    """

    def __init__(
        self,
        config: "EmailIngestConfig",
        pipeline: "IngestPipeline",
    ) -> None:
        """
        Args:
            config: Validated EmailIngestConfig from config/ingest.yaml.
            pipeline: IngestPipeline instance to run attachments through.
        """
        self._cfg = config
        self._pipeline = pipeline

    # ── Public API ────────────────────────────────────────────────────────────

    def poll_once(self) -> int:
        """
        Run a single poll cycle: connect → search → ingest → disconnect.

        Returns:
            Number of attachments successfully handed to IngestPipeline.
        """
        if not self._cfg.enabled:
            logger.debug("EmailWatcher: email ingest is disabled — skipping poll")
            return 0

        logger.info(
            f"EmailWatcher: polling {self._cfg.imap_host}:{self._cfg.imap_port} "
            f"folder={self._cfg.folder!r} filter={self._cfg.subject_filter!r}"
        )

        try:
            conn = self._connect()
        except Exception as exc:
            logger.error(f"EmailWatcher: IMAP connection failed — {exc}")
            return 0

        ingested_count = 0
        try:
            conn.select(self._cfg.folder)
            message_ids = self._search_unread(conn)
            logger.info(f"EmailWatcher: found {len(message_ids)} matching message(s)")

            for msg_id in message_ids:
                count = self._process_message(conn, msg_id)
                ingested_count += count
                if count > 0 and self._cfg.mark_read_after_ingest:
                    self._mark_read(conn, msg_id)
        except Exception as exc:
            logger.error(f"EmailWatcher: poll error — {exc}")
        finally:
            try:
                conn.logout()
            except Exception:
                pass

        logger.info(f"EmailWatcher: poll complete — {ingested_count} attachment(s) ingested")
        return ingested_count

    def watch(self) -> None:
        """
        Blocking polling loop — polls every `poll_interval_seconds` until interrupted.

        Intended to be run in a daemon thread or background process.
        Catches all exceptions per cycle so a transient network error does not
        terminate the loop.

        Raises:
            KeyboardInterrupt: Propagated to caller so the process can shut down.
        """
        logger.info(
            f"EmailWatcher: starting polling loop "
            f"(interval={self._cfg.poll_interval_seconds}s)"
        )
        while True:
            try:
                self.poll_once()
            except KeyboardInterrupt:
                logger.info("EmailWatcher: stopping (KeyboardInterrupt)")
                raise
            except Exception as exc:
                logger.error(f"EmailWatcher: unexpected error in poll cycle — {exc}")

            logger.debug(
                f"EmailWatcher: sleeping {self._cfg.poll_interval_seconds}s "
                f"until next poll"
            )
            time.sleep(self._cfg.poll_interval_seconds)

    # ── Private helpers ───────────────────────────────────────────────────────

    def _connect(self) -> imaplib.IMAP4 | imaplib.IMAP4_SSL:
        """Open an authenticated IMAP connection."""
        if self._cfg.use_ssl:
            conn: imaplib.IMAP4 = imaplib.IMAP4_SSL(
                self._cfg.imap_host, self._cfg.imap_port
            )
        else:
            conn = imaplib.IMAP4(self._cfg.imap_host, self._cfg.imap_port)
            conn.starttls()

        conn.login(self._cfg.username, self._cfg.password)
        logger.debug(f"EmailWatcher: authenticated as {self._cfg.username!r}")
        return conn

    def _search_unread(self, conn: imaplib.IMAP4) -> list[bytes]:
        """
        Return message IDs of unread messages whose subject contains the filter.

        Uses IMAP SEARCH with UNSEEN + SUBJECT criteria.
        """
        subject_filter = self._cfg.subject_filter
        # IMAP SEARCH criteria: UNSEEN messages with matching subject
        status, data = conn.search(None, "UNSEEN", f'SUBJECT "{subject_filter}"')
        if status != "OK" or not data or not data[0]:
            return []
        return data[0].split()

    def _process_message(self, conn: imaplib.IMAP4, msg_id: bytes) -> int:
        """
        Fetch a single message, extract attachments, and ingest them.

        Returns:
            Number of attachments ingested from this message.
        """
        status, msg_data = conn.fetch(msg_id, "(RFC822)")
        if status != "OK" or not msg_data or msg_data[0] is None:
            logger.warning(f"EmailWatcher: failed to fetch message {msg_id}")
            return 0

        raw_bytes = msg_data[0][1]  # type: ignore[index]
        msg = email.message_from_bytes(raw_bytes, policy=email.policy.default)

        subject = msg.get("Subject", "(no subject)")
        sender = msg.get("From", "(unknown)")
        logger.info(f"EmailWatcher: processing message from={sender!r} subject={subject!r}")

        ingested = 0
        with tempfile.TemporaryDirectory(prefix="garminlens_email_") as tmp_dir:
            tmp_path = Path(tmp_dir)
            attachments = self._extract_attachments(msg, tmp_path)

            for attachment_path in attachments:
                logger.info(f"EmailWatcher: ingesting attachment {attachment_path.name}")
                try:
                    results = self._pipeline.ingest(attachment_path)
                    for result in results:
                        logger.info(
                            f"EmailWatcher: ingest result "
                            f"{attachment_path.name} → "
                            f"status={result.status.value}, "
                            f"activity_id={result.activity_id}"
                        )
                    ingested += 1
                except Exception as exc:
                    logger.error(
                        f"EmailWatcher: failed to ingest {attachment_path.name} — {exc}"
                    )

        return ingested

    def _extract_attachments(
        self,
        msg: email.message.Message,
        dest_dir: Path,
    ) -> list[Path]:
        """
        Walk message MIME parts and save attachments with matching extensions.

        Args:
            msg: Parsed email.message.Message.
            dest_dir: Temp directory to save attachments into.

        Returns:
            Paths to saved attachment files.
        """
        allowed_exts = {ext.lower() for ext in self._cfg.attachment_extensions}
        saved: list[Path] = []

        for part in msg.walk():
            # Skip multipart containers
            if part.get_content_maintype() == "multipart":
                continue

            filename = part.get_filename()
            if not filename:
                continue

            suffix = Path(filename).suffix.lower()
            if suffix not in allowed_exts:
                logger.debug(
                    f"EmailWatcher: skipping attachment {filename!r} "
                    f"(extension {suffix!r} not in {allowed_exts})"
                )
                continue

            payload = part.get_payload(decode=True)
            if not payload:
                logger.warning(f"EmailWatcher: attachment {filename!r} has empty payload")
                continue

            dest = dest_dir / filename
            dest.write_bytes(payload)
            saved.append(dest)
            logger.debug(f"EmailWatcher: saved attachment {filename!r} ({len(payload)} bytes)")

        return saved

    def _mark_read(self, conn: imaplib.IMAP4, msg_id: bytes) -> None:
        """Set the \\Seen flag on a message after successful ingest."""
        conn.store(msg_id, "+FLAGS", "\\Seen")
        logger.debug(f"EmailWatcher: marked message {msg_id} as read")
