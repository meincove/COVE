import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

export type SavedOutfit = { id: string; createdAt: string; slugs: string[] };

type WardrobeState = {
  wishlist: string[]; // product slugs; names, prices and stock are always read live
  outfits: SavedOutfit[];
  toggleWish: (slug: string) => void;
  saveOutfit: (slugs: string[]) => void;
  removeOutfit: (id: string) => void;
};

// shortcut: kept in this browser only, so it does not follow the shopper to another device.
// Upgrade when the backend can store it per account.
export const useWardrobeStore = create<WardrobeState>()(
  persist(
    (set) => ({
      wishlist: [],
      outfits: [],
      toggleWish: (slug) =>
        set((s) => ({
          wishlist: s.wishlist.includes(slug) ? s.wishlist.filter((x) => x !== slug) : [slug, ...s.wishlist],
        })),
      saveOutfit: (slugs) =>
        set((s) => {
          const id = [...slugs].sort().join("|"); // saving the same outfit twice keeps one
          return s.outfits.some((o) => o.id === id)
            ? s
            : { outfits: [{ id, createdAt: new Date().toISOString(), slugs }, ...s.outfits] };
        }),
      removeOutfit: (id) => set((s) => ({ outfits: s.outfits.filter((o) => o.id !== id) })),
    }),
    { name: "cove_wardrobe", storage: createJSONStorage(() => window.localStorage) },
  ),
);
