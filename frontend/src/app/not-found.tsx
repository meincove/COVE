import Link from "next/link"

export default function NotFound() {
  return (
    <main className="min-h-screen flex flex-col items-center justify-center gap-4 bg-white text-black p-6 text-center">
      <h1 className="text-3xl font-bold">This page doesn&apos;t exist</h1>
      <p className="text-gray-600">The link may be old, or the page has moved.</p>
      <Link href="/shopping" className="mt-2 px-6 py-3 rounded-full bg-black text-white font-semibold">Browse the collection</Link>
    </main>
  )
}
