"use client";

import React from "react";
import { motion } from "framer-motion";
import { Sparkles, Palette, Shirt, Heart, TrendingUp } from "lucide-react";
import { useUser } from "@clerk/nextjs";
import type { Wardrobe } from "@/hooks/useWardrobe";
import { ranked } from "@/lib/wardrobe";

export default function StyleProfile({ closet, wishlist }: Pick<Wardrobe, "closet" | "wishlist">) {
    const { user } = useUser();
    const displayName = user?.firstName || "there";

    const liked = [...closet.map((c) => c.product), ...wishlist];
    const colors = [...closet.flatMap((c) => c.color ?? []), ...wishlist.flatMap((p) => p.colors[0] ?? [])];
    const topColors = ranked(colors.map((c) => c.colorName)).slice(0, 5);
    const topBrands = ranked(liked.map((p) => p.brand)).slice(0, 5);
    const topTypes = ranked(liked.map((p) => p.type)).slice(0, 4);
    const topSizes = ranked(closet.map((c) => c.size)).slice(0, 3);

    if (!liked.length) {
        return (
            <div className="text-center py-16">
                <Sparkles className="h-16 w-16 mx-auto text-gray-300 mb-4" />
                <h3 className="text-lg font-medium text-gray-900">Your style profile starts here</h3>
                <p className="text-gray-500 mt-1">It builds up from what you buy and what you save to your wishlist.</p>
            </div>
        );
    }

    return (
        <div className="space-y-6">
            {/* Hero Card */}
            <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                className="bg-gradient-to-br from-gray-900 to-gray-800 rounded-3xl p-8 text-white relative overflow-hidden"
            >
                {/* Decorative */}
                <div className="absolute top-0 right-0 w-64 h-64 bg-white/5 rounded-full -translate-y-1/2 translate-x-1/2" />
                <div className="absolute bottom-0 left-0 w-48 h-48 bg-white/5 rounded-full translate-y-1/2 -translate-x-1/2" />

                <div className="relative z-10">
                    <div className="flex items-center gap-2 text-white/60 text-sm mb-2">
                        <Sparkles className="h-4 w-4" />
                        Based on what you bought and saved
                    </div>
                    <h2 className="text-3xl font-bold mb-2">{displayName}'s Style</h2>
                    <div className="inline-flex items-center gap-2 bg-white/10 rounded-full px-4 py-2 text-lg font-medium capitalize">
                        <span className="w-2 h-2 bg-emerald-400 rounded-full" />
                        {[topColors[0]?.name, topTypes[0]?.name].filter(Boolean).join(" ")}
                    </div>
                    <p className="mt-4 text-white/70 max-w-xl leading-relaxed">
                        Your most frequent colour and type across {liked.length} item{liked.length === 1 ? "" : "s"}.
                    </p>
                </div>
            </motion.div>

            {/* Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                {/* Color Palette */}
                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.1 }}
                    className="bg-white rounded-2xl border border-gray-100 p-6"
                >
                    <div className="flex items-center gap-2 mb-4">
                        <Palette className="h-5 w-5 text-gray-400" />
                        <h3 className="font-semibold text-gray-900">Color Palette</h3>
                    </div>
                    <div className="flex flex-wrap gap-3">
                        {topColors.map(({ name }) => (
                            <div key={name} className="flex flex-col items-center gap-2">
                                <div
                                    className="w-12 h-12 rounded-xl border border-gray-200 shadow-sm"
                                    style={{ backgroundColor: colors.find((c) => c.colorName === name)?.hex }}
                                />
                                <span className="text-xs text-gray-500 capitalize">{name}</span>
                            </div>
                        ))}
                    </div>
                </motion.div>

                {/* Favorite Brands */}
                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.2 }}
                    className="bg-white rounded-2xl border border-gray-100 p-6"
                >
                    <div className="flex items-center gap-2 mb-4">
                        <Heart className="h-5 w-5 text-gray-400" />
                        <h3 className="font-semibold text-gray-900">Favorite Brands</h3>
                    </div>
                    <div className="flex flex-wrap gap-2">
                        {topBrands.map((brand) => (
                            <span
                                key={brand.name}
                                className="px-3 py-1.5 bg-gray-100 rounded-full text-sm font-medium text-gray-700"
                            >
                                {brand.name}
                            </span>
                        ))}
                    </div>
                </motion.div>

                {/* Sizes */}
                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.3 }}
                    className="bg-white rounded-2xl border border-gray-100 p-6"
                >
                    <div className="flex items-center gap-2 mb-4">
                        <Shirt className="h-5 w-5 text-gray-400" />
                        <h3 className="font-semibold text-gray-900">Sizes You Buy</h3>
                    </div>
                    {topSizes.length === 0 && <p className="text-sm text-gray-500">Appears after your first order.</p>}
                    <div className="flex gap-4">
                        {topSizes.map(({ name, count }) => (
                            <div key={name} className="text-center">
                                <div className="w-12 h-12 mx-auto bg-gray-100 rounded-xl flex items-center justify-center font-bold text-gray-900">{name}</div>
                                <p className="text-xs text-gray-500 mt-2">{count} item{count === 1 ? "" : "s"}</p>
                            </div>
                        ))}
                    </div>
                </motion.div>

                {/* Category Breakdown */}
                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.4 }}
                    className="bg-white rounded-2xl border border-gray-100 p-6 md:col-span-2 lg:col-span-3"
                >
                    <div className="flex items-center gap-2 mb-4">
                        <TrendingUp className="h-5 w-5 text-gray-400" />
                        <h3 className="font-semibold text-gray-900">What You Like</h3>
                    </div>
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                        {topTypes.map((cat) => (
                            <div key={cat.name}>
                                <div className="flex items-end gap-2 mb-2">
                                    <span className="text-2xl font-bold text-gray-900">{cat.percentage}%</span>
                                </div>
                                <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                                    <motion.div
                                        initial={{ width: 0 }}
                                        animate={{ width: `${cat.percentage}%` }}
                                        transition={{ duration: 1, delay: 0.5 }}
                                        className="h-full bg-black rounded-full"
                                    />
                                </div>
                                <p className="text-sm text-gray-500 mt-2 capitalize">{cat.name}</p>
                            </div>
                        ))}
                    </div>
                </motion.div>
            </div>
        </div>
    );
}
