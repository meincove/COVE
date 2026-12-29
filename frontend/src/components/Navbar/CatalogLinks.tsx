import Link from "next/link"

// The product types in the catalogue
const TYPES = [
    ["tee", "Tees"], ["hoodie", "Hoodies"], ["sweatshirt", "Sweatshirts"], ["sweater", "Sweaters"], ["jacket", "Jackets"],
    ["pants", "Pants"], ["shorts", "Shorts"], ["skirt", "Skirts"], ["dress", "Dresses"], ["accessories", "Accessories"],
]

export default function CatalogLinks({ onNavigate }: { onNavigate: () => void }) {
    return (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            {TYPES.map(([type, label]) => (
                <Link
                    key={type}
                    href={`/shopping/${type}`}
                    onClick={onNavigate}
                    className="px-5 py-4 rounded-2xl bg-gray-50 text-black hover:bg-black hover:text-white transition-colors text-sm font-semibold"
                >
                    {label}
                </Link>
            ))}
        </div>
    )
}
