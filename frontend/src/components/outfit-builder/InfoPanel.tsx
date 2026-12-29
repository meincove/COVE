import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { useOutfitStore } from '@/hooks/useOutfitStore';
import ProductConfigurator from '@/components/product/ProductConfigurator';
import { Shirt, Info } from 'lucide-react';

type Color = { variantId: string; colorName: string; hex: string; images: string[]; sizes: Record<string, number> };
type Product = {
    name: string; tier: string; type: string; fit?: string | null; material: string;
    price: number; description: string; affiliateUrl?: string; colors: Color[];
};

// Real colours, sizes and stock. The AI core's items carry only a title, price and image.
function ProductOptions({ slug }: { slug: string }) {
    const [product, setProduct] = useState<Product | null>(null);
    const [failed, setFailed] = useState(false);
    const [colorIndex, setColorIndex] = useState(0);

    useEffect(() => {
        const controller = new AbortController();
        fetch(`/api/catalog/product?slug=${encodeURIComponent(slug)}`, { signal: controller.signal })
            .then(res => (res.ok ? res.json() : Promise.reject(new Error(`HTTP ${res.status}`))))
            .then(({ product }) => (product.colors.length ? setProduct(product) : setFailed(true)))
            .catch(err => { if (err.name !== 'AbortError') setFailed(true); });
        return () => controller.abort();
    }, [slug]);

    if (failed) return <p className="text-sm text-gray-600">We couldn&apos;t load this product&apos;s sizes and colours.</p>;
    if (!product) return <p className="text-sm text-gray-500" role="status">Loading sizes and colours…</p>;

    const color = product.colors[colorIndex];
    return (
        <>
            <ProductConfigurator
                {...product}
                slug={slug}
                fit={product.fit || ''}
                sizes={color.sizes}
                defaultColor={color}
                variantId={color.variantId}
                selectedColorIndex={colorIndex}
                setSelectedColorIndex={setColorIndex}
                initialQuantity={1}
            />
            <p className="text-sm text-gray-600 leading-relaxed">{product.description}</p>
            <Link href={`/product/${slug}`} className="text-sm font-medium underline">View product page</Link>
        </>
    );
}

const InfoPanel: React.FC = () => {
    const { categories, anchoredItem } = useOutfitStore();

    // Find the anchored item
    const item = anchoredItem
        ? categories[anchoredItem.category]?.candidates.find(c => c.slug === anchoredItem.slug)
        : null;

    if (!item) {
        return (
            <div className="h-full bg-white border-r border-gray-200 p-6 flex flex-col items-center justify-center text-center text-gray-400">
                <Info className="w-12 h-12 mb-4 opacity-50" />
                <h3 className="text-lg font-medium text-gray-600 mb-2">No Item Selected</h3>
                <p className="text-sm">Click the anchor icon <span className="inline-block w-4 h-4 border border-gray-400 rounded-full"></span> on any product to view details.</p>
            </div>
        );
    }

    return (
        <div className="h-full bg-white border-r border-gray-200 flex flex-col overflow-hidden">
            {/* Header Image */}
            <div className="relative h-64 bg-gray-100 flex-shrink-0">
                {item.imageUrl ? (
                    <img src={item.imageUrl} alt={item.title} className="w-full h-full object-cover" />
                ) : (
                    <div className="w-full h-full flex items-center justify-center text-gray-300">
                        <Shirt className="w-16 h-16" />
                    </div>
                )}
                <div className="absolute bottom-0 inset-x-0 bg-gradient-to-t from-black/60 to-transparent p-4">
                    <span className="text-xs font-bold text-white uppercase tracking-wider bg-black/30 px-2 py-1 rounded-full backdrop-blur-sm">
                        {anchoredItem?.category}
                    </span>
                </div>
            </div>

            {/* Content */}
            <div className="flex-1 overflow-y-auto p-6 space-y-6">
                <div>
                    <h2 className="text-2xl font-bold text-gray-900 leading-tight mb-2">{item.title}</h2>
                    <p className="text-xl font-medium text-gray-700">€{item.price.toFixed(2)}</p>
                    {item.stylist_note && <p className="mt-2 text-sm text-gray-600">{item.stylist_note}</p>}
                </div>

                <ProductOptions key={item.slug} slug={item.slug} />
            </div>
        </div>
    );
};

export default InfoPanel;
