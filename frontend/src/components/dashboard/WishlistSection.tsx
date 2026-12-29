"use client";

import React from "react";
import { motion } from "framer-motion";
import Link from "next/link";
import { Heart, Package, ShoppingBag, Trash2 } from "lucide-react";
import type { Product } from "@/lib/wardrobe";
import { useWardrobeStore } from "@/store/wardrobeStore";
import { formatCurrency } from "@/utils/money";

export default function WishlistSection({ items }: { items: Product[] }) {
    const toggleWish = useWardrobeStore((s) => s.toggleWish);
    const inStock = (p: Product) => Object.values(p.sizes).some((n) => n > 0);

    return (
        <div className="space-y-6">
            {/* Stats */}
            <div className="flex items-center gap-6 p-4 bg-white rounded-2xl border border-gray-100">
                <div className="flex items-center gap-3">
                    <div className="w-10 h-10 bg-red-50 rounded-xl flex items-center justify-center">
                        <Heart className="h-5 w-5 text-red-500" />
                    </div>
                    <div>
                        <p className="text-2xl font-bold text-gray-900">{items.length}</p>
                        <p className="text-sm text-gray-500">Saved Items</p>
                    </div>
                </div>
                <div className="h-10 w-px bg-gray-200" />
                <div className="flex items-center gap-3">
                    <div className="w-10 h-10 bg-green-50 rounded-xl flex items-center justify-center">
                        <Package className="h-5 w-5 text-green-500" />
                    </div>
                    <div>
                        <p className="text-2xl font-bold text-gray-900">{items.filter(inStock).length}</p>
                        <p className="text-sm text-gray-500">In Stock</p>
                    </div>
                </div>
            </div>

            {/* Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
                {items.map((item, idx) => (
                    <motion.div
                        key={item.slug}
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: idx * 0.05 }}
                        className="group bg-white rounded-2xl border border-gray-100 overflow-hidden hover:shadow-lg transition"
                    >
                        {/* Image */}
                        <div className="aspect-square bg-gray-100 relative">
                            <img src={item.colors[0]?.images[0]} alt={item.name} className="absolute inset-0 w-full h-full object-cover" />

                            {/* Badges */}
                            <div className="absolute top-3 left-3 flex flex-col gap-2">
                                {!inStock(item) && (
                                    <span className="bg-gray-800 text-white text-xs font-medium px-2 py-1 rounded-full">
                                        Out of Stock
                                    </span>
                                )}
                            </div>

                            {/* Remove Button */}
                            <button
                                onClick={() => toggleWish(item.slug)}
                                aria-label={`Remove ${item.name} from wishlist`}
                                className="absolute top-3 right-3 p-2 bg-white/90 rounded-full hover:bg-red-50 hover:text-red-500 transition"
                            >
                                <Trash2 className="h-4 w-4" />
                            </button>
                        </div>

                        {/* Info */}
                        <div className="p-4">
                            <p className="text-sm text-gray-500">{item.brand}</p>
                            <p className="font-medium text-gray-900 truncate mt-0.5">{item.name}</p>
                            <div className="flex items-center gap-2 mt-2">
                                <span className="font-bold text-gray-900">{formatCurrency(item.price)}</span>
                            </div>

                            <Link
                                href={`/product/${item.slug}`}
                                className="w-full mt-3 py-2 rounded-xl text-sm font-medium flex items-center justify-center gap-2 bg-black text-white hover:bg-gray-800 transition"
                            >
                                <ShoppingBag className="h-4 w-4" />
                                Choose size
                            </Link>
                        </div>
                    </motion.div>
                ))}
            </div>

            {/* Empty State */}
            {items.length === 0 && (
                <div className="text-center py-16">
                    <Heart className="h-16 w-16 mx-auto text-gray-300 mb-4" />
                    <h3 className="text-lg font-medium text-gray-900">Your wishlist is empty</h3>
                    <p className="text-gray-500 mt-1">Tap the heart on any product to save it here.</p>
                </div>
            )}
        </div>
    );
}
