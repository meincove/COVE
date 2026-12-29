"use client"

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <main className="min-h-screen flex flex-col items-center justify-center gap-4 bg-white text-black p-6 text-center">
      <h1 className="text-3xl font-bold">Something went wrong</h1>
      <p className="text-gray-600">Your cart is safe. Please try again.</p>
      <button onClick={reset} className="mt-2 px-6 py-3 rounded-full bg-black text-white font-semibold">Try again</button>
    </main>
  )
}
