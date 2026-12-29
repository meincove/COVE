"use client"

import { useEffect, useState } from "react"

// The free hosting sleeps when unused, so the first visitor waits. Say so once the wait is noticeable.
export default function WakingNote() {
    const [slow, setSlow] = useState(false)
    useEffect(() => {
        const timer = setTimeout(() => setSlow(true), 5000)
        return () => clearTimeout(timer)
    }, [])
    return <p role="status" className="mt-4 text-sm text-gray-500">{slow && "The shop is waking up. This can take up to a minute."}</p>
}
