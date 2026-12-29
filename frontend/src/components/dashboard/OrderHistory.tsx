"use client";

import React from "react";
import { motion } from "framer-motion";
import Link from "next/link";
import { Package, CheckCircle, Clock, type LucideIcon } from "lucide-react";
import type { Wardrobe } from "@/hooks/useWardrobe";
import { slugFromProductId } from "@/lib/wardrobe";
import { formatCurrency, formatOrderDate, parsePrice } from "@/utils/money";

const statusConfig: Record<string, { label: string; icon: LucideIcon; color: string }> = {
    PENDING: { label: "Payment pending", icon: Clock, color: "text-yellow-600 bg-yellow-50" },
    PAID: { label: "Paid", icon: CheckCircle, color: "text-green-600 bg-green-50" },
    FAILED: { label: "Payment failed", icon: Package, color: "text-red-600 bg-red-50" },
    REFUNDED: { label: "Refunded", icon: Package, color: "text-gray-600 bg-gray-100" },
};

export default function OrderHistory({ orders, products }: Pick<Wardrobe, "orders" | "products">) {
    return (
        <div className="space-y-4">
            {orders.map((order, idx) => {
                const status = statusConfig[order.status] ?? statusConfig.PENDING;
                const StatusIcon = status.icon;

                return (
                    <motion.div
                        key={order.id}
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: idx * 0.1 }}
                        className="bg-white rounded-2xl border border-gray-100 p-6 hover:shadow-md transition"
                    >
                        {/* Header */}
                        <div className="flex items-start justify-between mb-4">
                            <div>
                                <div className="flex items-center gap-3">
                                    <h3 className="font-semibold text-gray-900">Order #{order.id}</h3>
                                    <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium ${status.color}`}>
                                        <StatusIcon className="h-3.5 w-3.5" />
                                        {status.label}
                                    </span>
                                </div>
                                <p className="text-sm text-gray-500 mt-1">Ordered on {formatOrderDate(order.created_at)}</p>
                            </div>
                            <div className="text-right">
                                <p className="font-bold text-gray-900">{formatCurrency(parsePrice(order.total_price))}</p>
                                <p className="text-sm text-gray-500">{order.items.length} item{order.items.length === 1 ? '' : 's'}</p>
                            </div>
                        </div>

                        {/* Items */}
                        <div className="border-t border-gray-100 pt-4 space-y-3">
                            {order.items.map((item) => {
                                const slug = slugFromProductId(item.product_id);
                                const product = products[slug];
                                const image = product?.colors.find(c => c.variantId === item.variant_id)?.images[0];
                                return (
                                    <div key={item.id} className="flex items-center gap-4">
                                        <div className="w-14 h-14 bg-gray-100 rounded-xl flex items-center justify-center overflow-hidden">
                                            {image ? <img src={image} alt="" className="w-full h-full object-cover" /> : <Package className="h-6 w-6 text-gray-400" />}
                                        </div>
                                        <div className="flex-1 min-w-0">
                                            {product
                                                ? <Link href={`/product/${slug}`} className="font-medium text-gray-900 hover:underline">{product.name}</Link>
                                                : <p className="font-medium text-gray-900">{item.product_id}</p>}
                                            <p className="text-sm text-gray-500">Size {item.size} · Qty {item.quantity}</p>
                                        </div>
                                        <p className="font-medium text-gray-900">{formatCurrency(parsePrice(item.price))}</p>
                                    </div>
                                );
                            })}
                        </div>
                    </motion.div>
                );
            })}

            {/* Empty State */}
            {orders.length === 0 && (
                <div className="text-center py-16">
                    <Package className="h-16 w-16 mx-auto text-gray-300 mb-4" />
                    <h3 className="text-lg font-medium text-gray-900">No orders yet</h3>
                    <p className="text-gray-500 mt-1">When you make a purchase, it will appear here.</p>
                </div>
            )}
        </div>
    );
}
