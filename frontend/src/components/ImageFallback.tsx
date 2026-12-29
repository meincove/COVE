"use client"

import { useEffect } from "react"

const FALLBACK = "/clothing-images/fallback.jpg"

// Some catalogue photos no longer exist at their source. "error" does not bubble, so listen in the capture phase.
export default function ImageFallback() {
  useEffect(() => {
    const swap = (img: HTMLImageElement) => {
      if (img.src.endsWith(FALLBACK)) return
      img.srcset = ""
      img.src = FALLBACK
    }
    const onError = (e: Event) => {
      if (e.target instanceof HTMLImageElement) swap(e.target)
    }
    document.addEventListener("error", onError, true)
    // Images that failed before this ran
    for (const img of document.images) if (img.complete && img.src && !img.naturalWidth) swap(img)
    return () => document.removeEventListener("error", onError, true)
  }, [])
  return null
}
