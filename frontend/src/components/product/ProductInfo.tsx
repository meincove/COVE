type ProductInfoProps = {
  name: string
  price: number
  material: string
  description: string
  tier: string
  type: string
  fit: string
}

export default function ProductInfo({
  name,
  price,
  material,
  description,
  tier,
  type,
  fit,
}: ProductInfoProps) {
  return (
    <div className="flex flex-col gap-6 text-black">
      {/* Header Group */}
      <div>
        <div className="text-xs font-bold tracking-widest text-red-600 mb-4 uppercase">
          {tier} Collection
        </div>

        {/* Artistic Typography */}
        <div className="relative pt-2 pb-4 overflow-hidden">
          {/* Brand Name - Huge, Faded, Block - Auto-scales to fit 80% width */}
          <p
            aria-hidden
            className="font-black text-black/[0.05] uppercase tracking-tighter leading-[0.8] select-none whitespace-nowrap box-content"
            style={{
              width: '78%',
              paddingRight: '4px',
              fontSize: `clamp(2rem, ${Math.max(4, 28 / (name.split(' ')[0]?.length || 1))}vw, 7rem)`,
            }}
          >
            {name.split(' ')[0]}
          </p>

          {/* Product Name (Type) - Below, Sharp (Next Row) */}
          <h1 className="text-2xl xl:text-4xl break-words font-black text-black uppercase tracking-tighter leading-[0.9] mt-2 ml-1 relative z-10">
            {name.split(' ').slice(1).join(' ') || name}
          </h1>
        </div>

        <p className="text-xl font-medium mt-4 text-black/70">
          €{price.toFixed(2)}
        </p>
      </div>

      {/* Description Block */}
      <div className="prose prose-sm text-black/80 leading-relaxed">
        <p>{description}</p>
      </div>

      {/* Details Grid */}
      <div className="grid grid-cols-2 gap-y-4 gap-x-2 pt-4 border-t border-black/10">
        <div>
          <span className="block text-[10px] uppercase tracking-widest text-black/40 mb-1">Material</span>
          <span className="text-sm font-semibold">{material}</span>
        </div>
        <div>
          <span className="block text-[10px] uppercase tracking-widest text-black/40 mb-1">Fit</span>
          <span className="text-sm font-semibold">{fit || 'Regular'}</span>
        </div>
        <div>
          <span className="block text-[10px] uppercase tracking-widest text-black/40 mb-1">Type</span>
          <span className="text-sm font-semibold">{type}</span>
        </div>
      </div>

    </div>
  )
}
