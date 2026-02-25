import { create } from "zustand";

interface UIStore {
  // Drawer
  drawerActivityId: string | null;
  openDrawer: (activityId: string) => void;
  closeDrawer: () => void;

  // Compare mode
  compareMode: boolean;
  compareIds: [string | null, string | null];
  toggleCompareMode: () => void;
  setCompareId: (slot: 0 | 1, id: string) => void;
  clearCompare: () => void;

  // Command palette
  paletteOpen: boolean;
  openPalette: () => void;
  closePalette: () => void;

  // Unit system
  unitSystem: "meters" | "yards";
  toggleUnitSystem: () => void;

  // Time window (days) for trend display
  timeWindowDays: 7 | 14 | 28;
  setTimeWindow: (days: 7 | 14 | 28) => void;
}

export const useUIStore = create<UIStore>((set) => ({
  drawerActivityId: null,
  openDrawer: (activityId) => set({ drawerActivityId: activityId }),
  closeDrawer: () => set({ drawerActivityId: null }),

  compareMode: false,
  compareIds: [null, null],
  toggleCompareMode: () => set((s) => ({ compareMode: !s.compareMode })),
  setCompareId: (slot, id) =>
    set((s) => {
      const ids: [string | null, string | null] = [...s.compareIds] as [string | null, string | null];
      ids[slot] = id;
      return { compareIds: ids };
    }),
  clearCompare: () => set({ compareIds: [null, null] }),

  paletteOpen: false,
  openPalette: () => set({ paletteOpen: true }),
  closePalette: () => set({ paletteOpen: false }),

  unitSystem: "meters",
  toggleUnitSystem: () =>
    set((s) => ({ unitSystem: s.unitSystem === "meters" ? "yards" : "meters" })),

  timeWindowDays: 28,
  setTimeWindow: (days) => set({ timeWindowDays: days }),
}));
