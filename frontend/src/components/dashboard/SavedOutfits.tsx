"use client";

import React from "react";
import { motion } from "framer-motion";
import Link from "next/link";
import { Sparkles, Trash2 } from "lucide-react";
import type { Wardrobe } from "@/hooks/useWardrobe";
import { useWardrobeStore } from "@/store/wardrobeStore";
import { formatCurrency, formatOrderDate } from "@/utils/money";

export default function SavedOutfits({ outfits, products }: Pick<Wardrobe, "outfits" | "products">) {
    const removeOutfit = useWardrobeStore((s) => s.removeOutfit);

    return (
        <div className="space-y-6">
            {/* Header */}
            <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-sm font-medium text-gray-600">{outfits.length} outfit{outfits.length === 1 ? "" : "s"}</p>
                <Link
                    href="/outfit-builder"
                    className="flex items-center gap-2 px-4 py-2 bg-black text-white rounded-full text-sm font-medium hover:bg-gray-800 transition"
                >
                    <Sparkles className="h-4 w-4" />
                    Ask Bubbles for an Outfit
                </Link>
            </div>

            {/* Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                {outfits.map((outfit, idx) => {
                    const items = outfit.slugs.flatMap((s) => products[s] ?? []);
                    return (
                        <motion.div
                            key={outfit.id}
                            initial={{ opacity: 0, y: 20 }}
                            animate={{ opacity: 1, y: 0 }}
                            transition={{ delay: idx * 0.1 }}
                            className="bg-white rounded-2xl border border-gray-100 overflow-hidden hover:shadow-lg transition-all"
                        >
                            <div className="aspect-[4/3] bg-gray-50 p-4 grid grid-cols-2 gap-2">
                                {items.slice(0, 4).map((p) => (
                                    <Link key={p.slug} href={`/product/${p.slug}`} className="bg-gray-100 rounded-xl overflow-hidden min-h-0">
                                        <img src={p.colors[0]?.images[0]} alt={p.name} className="w-full h-full object-cover" />
                                    </Link>
                                ))}
                            </div>
                            <div className="p-4 flex items-start justify-between">
                                <div>
                                    <h3 className="font-semibold text-gray-900 capitalize">{[...new Set(items.map((p) => p.type))].join(", ") || "No longer available"}</h3>
                                    <p className="text-sm text-gray-500 mt-0.5">
                                        {formatCurrency(items.reduce((sum, p) => sum + p.price, 0))} · Saved {formatOrderDate(outfit.createdAt)}
                                    </p>
                                </div>
                                <button onClick={() => removeOutfit(outfit.id)} aria-label="Remove outfit" className="p-2 hover:bg-gray-100 rounded-full transition">
                                    <Trash2 className="h-4 w-4 text-gray-400" />
                                </button>
                            </div>
                        </motion.div>
                    );
                })}
            </div>

            {/* Empty State */}
            {outfits.length === 0 && (
                <div className="text-center py-16">
                    <Sparkles className="h-16 w-16 mx-auto text-gray-300 mb-4" />
                    <h3 className="text-lg font-medium text-gray-900">No outfits yet</h3>
                    <p className="text-gray-500 mt-1">Build one with Bubbles, then press “Save outfit”.</p>
                    <Link
                        href="/outfit-builder"
                        className="inline-block mt-4 px-6 py-2 bg-black text-white rounded-full text-sm font-medium hover:bg-gray-800 transition"
                    >
                        Create Outfit
                    </Link>
                </div>
            )}
        </div>
    );
}
