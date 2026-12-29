"use client";

import React from "react";
import { motion } from "framer-motion";
import Link from "next/link";
import { Plus, Grid3X3, List, Shirt, Search } from "lucide-react";
import { ranked, type ClosetItem } from "@/lib/wardrobe";

export default function ClosetGrid({ items }: { items: ClosetItem[] }) {
    const [activeCategory, setActiveCategory] = React.useState("All");
    const [viewMode, setViewMode] = React.useState<"grid" | "list">("grid");
    const [searchQuery, setSearchQuery] = React.useState("");

    const types = ranked(items.map(i => i.product.type));
    const categories = ["All", ...types.map(t => t.name)];
    const query = searchQuery.toLowerCase();
    const filteredItems = items.filter(({ product }) =>
        (activeCategory === "All" || product.type === activeCategory) &&
        `${product.name} ${product.brand}`.toLowerCase().includes(query)
    );

    return (
        <div className="space-y-6">
            {/* Stats Bar */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                {[
                    { label: "Total Items", value: items.length },
                    { label: "Top Type", value: types[0]?.name ?? "–" },
                    { label: "Top Brand", value: ranked(items.map(i => i.product.brand))[0]?.name ?? "–" },
                    { label: "Types", value: types.length },
                ].map((stat, idx) => (
                    <div key={idx} className="bg-white rounded-2xl p-4 border border-gray-100">
                        <p className="text-sm text-gray-500">{stat.label}</p>
                        <p className="text-xl font-bold text-gray-900 mt-1 capitalize">{stat.value}</p>
                    </div>
                ))}
            </div>

            {/* Toolbar */}
            <div className="flex flex-wrap items-center justify-between gap-4">
                {/* Search */}
                <div className="flex-1 min-w-[200px] max-w-md relative">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                    <input
                        type="text"
                        placeholder="Search your closet..."
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-gray-200 bg-white focus:outline-none focus:ring-2 focus:ring-black/5 focus:border-gray-300 transition"
                    />
                </div>

                {/* Category Pills */}
                <div className="flex flex-wrap items-center gap-2">
                    {categories.map((cat) => (
                        <button
                            key={cat}
                            onClick={() => setActiveCategory(cat)}
                            className={`px-4 py-2 rounded-full text-sm font-medium capitalize transition ${activeCategory === cat
                                    ? "bg-black text-white"
                                    : "bg-gray-100 text-gray-600 hover:bg-gray-200"
                                }`}
                        >
                            {cat}
                        </button>
                    ))}
                </div>

                {/* View Toggle */}
                <div className="flex items-center gap-1 bg-gray-100 rounded-lg p-1">
                    <button
                        onClick={() => setViewMode("grid")}
                        aria-label="Grid view"
                        className={`p-2 rounded-lg transition ${viewMode === "grid" ? "bg-white shadow-sm" : ""}`}
                    >
                        <Grid3X3 className="h-4 w-4" />
                    </button>
                    <button
                        onClick={() => setViewMode("list")}
                        aria-label="List view"
                        className={`p-2 rounded-lg transition ${viewMode === "list" ? "bg-white shadow-sm" : ""}`}
                    >
                        <List className="h-4 w-4" />
                    </button>
                </div>
            </div>

            {/* Grid */}
            <div className={`grid gap-4 ${viewMode === "grid" ? "grid-cols-2 md:grid-cols-3 lg:grid-cols-4" : "grid-cols-1"}`}>
                <Link
                    href="/shopping"
                    className={`${viewMode === "grid" ? "aspect-square" : "py-6"} rounded-2xl border-2 border-dashed border-gray-200 bg-gray-50 hover:bg-gray-100 hover:border-gray-300 transition flex flex-col items-center justify-center gap-3`}
                >
                    <div className="w-12 h-12 rounded-full bg-black text-white flex items-center justify-center">
                        <Plus className="h-6 w-6" />
                    </div>
                    <span className="text-sm font-medium text-gray-600">Find something new</span>
                </Link>

                {/* Item Cards */}
                {filteredItems.map(({ product, color, size }, idx) => (
                    <motion.div
                        key={`${color?.variantId ?? product.slug}-${size}`}
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: idx * 0.05 }}
                        className="bg-white rounded-2xl border border-gray-100 overflow-hidden hover:shadow-lg transition-shadow"
                    >
                        <Link href={`/product/${product.slug}`} className={viewMode === "grid" ? "block" : "flex items-center"}>
                            <img
                                src={(color ?? product.colors[0])?.images[0]}
                                alt=""
                                className={`${viewMode === "grid" ? "w-full aspect-square" : "w-24 h-24"} object-cover bg-gray-100`}
                            />
                            <div className="p-4 flex-1 min-w-0">
                                <p className="font-medium text-gray-900 truncate">{product.name}</p>
                                <div className="flex items-center justify-between mt-1">
                                    <p className="text-sm text-gray-500 capitalize">{[color?.colorName, size].filter(Boolean).join(" · ")}</p>
                                    <span className="text-xs bg-gray-100 px-2 py-1 rounded-full text-gray-600 capitalize">{product.type}</span>
                                </div>
                            </div>
                        </Link>
                    </motion.div>
                ))}
            </div>

            {/* Empty State */}
            {filteredItems.length === 0 && (
                <div className="text-center py-16">
                    <Shirt className="h-16 w-16 mx-auto text-gray-300 mb-4" />
                    <h3 className="text-lg font-medium text-gray-900">{items.length ? "No items found" : "Your closet is empty"}</h3>
                    <p className="text-gray-500 mt-1">{items.length ? "Try another filter or search." : "Everything you buy on COVE appears here."}</p>
                </div>
            )}
        </div>
    );
}
