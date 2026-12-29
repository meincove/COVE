'use client';

import React, { useState, useRef, useEffect } from 'react';
import { useOutfitStore } from '@/hooks/useOutfitStore';

type Tab = 'Chat' | 'Outfits' | 'Details';

interface ResizableLayoutProps {
    leftPanel: React.ReactNode;
    centerPanel: React.ReactNode;
    rightPanel: React.ReactNode;
}

export default function ResizableLayout({ leftPanel, centerPanel, rightPanel }: ResizableLayoutProps) {
    // Initial widths in percentage or pixels. Using pixels for stability.
    const [leftWidth, setLeftWidth] = useState(350);
    const [rightWidth, setRightWidth] = useState(400);

    // Below lg only one panel fits, so the panels become tabs. Hidden ones stay mounted: the chat may be mid-answer.
    const [tab, setTab] = useState<Tab>('Chat');
    const hasOutfits = useOutfitStore(s => Object.keys(s.categories).length > 0);
    const hasDetails = useOutfitStore(s => s.anchoredItem !== null);
    const panel = (name: Tab) => `max-lg:absolute max-lg:inset-0 max-lg:top-12 max-lg:h-auto max-lg:w-full ${tab === name ? '' : 'max-lg:invisible'}`;

    const containerRef = useRef<HTMLDivElement>(null);
    const isResizingLeft = useRef(false);
    const isResizingRight = useRef(false);

    useEffect(() => {
        const handleMouseMove = (e: MouseEvent) => {
            if (!containerRef.current) return;
            const bounds = containerRef.current.getBoundingClientRect();

            if (isResizingLeft.current) {
                const newWidth = e.clientX - bounds.left;
                if (newWidth > 250 && newWidth < 600) { // Min/Max constraints
                    setLeftWidth(newWidth);
                }
            }

            if (isResizingRight.current) {
                const newWidth = bounds.right - e.clientX;
                if (newWidth > 300 && newWidth < 600) { // Min/Max constraints
                    setRightWidth(newWidth);
                }
            }
        };

        const handleMouseUp = () => {
            isResizingLeft.current = false;
            isResizingRight.current = false;
            document.body.style.cursor = 'default';
            document.body.style.userSelect = 'auto'; // Re-enable selection
        };

        document.addEventListener('mousemove', handleMouseMove);
        document.addEventListener('mouseup', handleMouseUp);

        // Strict scroll lock for the page
        const originalOverflow = document.body.style.overflow;
        document.body.style.overflow = 'hidden';

        return () => {
            document.removeEventListener('mousemove', handleMouseMove);
            document.removeEventListener('mouseup', handleMouseUp);
            document.body.style.overflow = originalOverflow;
        };
    }, []);

    const startResizingLeft = () => {
        isResizingLeft.current = true;
        document.body.style.cursor = 'col-resize';
        document.body.style.userSelect = 'none'; // Prevent selection while dragging
    };

    const startResizingRight = () => {
        isResizingRight.current = true;
        document.body.style.cursor = 'col-resize';
        document.body.style.userSelect = 'none';
    };

    return (
        <div ref={containerRef} className="fixed inset-0 z-[100] flex h-[100dvh] w-full overflow-hidden bg-gray-50 overscroll-none">

            <div className="lg:hidden absolute inset-x-0 top-0 z-30 h-12 flex bg-white border-b border-gray-200">
                {(['Chat', 'Outfits', 'Details'] as const).map(name => (
                    <button
                        key={name}
                        type="button"
                        aria-pressed={tab === name}
                        onClick={() => setTab(name)}
                        className={`flex-1 text-sm font-medium border-b-2 ${tab === name ? 'border-black text-black' : 'border-transparent text-gray-500'}`}
                    >
                        {name}
                        {((name === 'Outfits' && hasOutfits) || (name === 'Details' && hasDetails)) && (
                            <span className="ml-1.5 inline-block h-2 w-2 rounded-full bg-emerald-500"><span className="sr-only">ready</span></span>
                        )}
                    </button>
                ))}
            </div>

            {/* Left Panel */}
            <div style={{ '--w': `${leftWidth}px` } as React.CSSProperties} className={`lg:w-[var(--w)] flex-shrink-0 h-full lg:relative z-20 shadow-xl bg-white ${panel('Details')}`}>
                {leftPanel}

                {/* Left Splitter */}
                <div
                    className="absolute top-0 right-0 w-1 h-full cursor-col-resize hover:bg-blue-500 transition-colors z-50 flex items-center justify-center opacity-0 hover:opacity-100 group"
                    onMouseDown={startResizingLeft}
                >
                    <div className="w-1 h-8 bg-gray-300 rounded-full group-hover:bg-white" />
                </div>
            </div>

            {/* Center Panel (Canvas) */}
            <div className={`flex-1 h-full min-w-0 z-10 lg:relative ${panel('Outfits')}`}>
                {centerPanel}
            </div>

            {/* Right Panel */}
            <div style={{ '--w': `${rightWidth}px` } as React.CSSProperties} className={`lg:w-[var(--w)] flex-shrink-0 h-full lg:relative z-20 bg-transparent pointer-events-none ${panel('Chat')}`}>
                {/* Right Splitter (Positioned on the left of this panel) */}
                <div
                    className="absolute top-0 left-0 w-1 h-full cursor-col-resize hover:bg-blue-500 transition-colors z-50 -ml-1 flex items-center justify-center opacity-0 hover:opacity-100 group pointer-events-auto"
                    onMouseDown={startResizingRight}
                >
                    <div className="w-1 h-8 bg-gray-300 rounded-full group-hover:bg-white" />
                </div>

                <div className="h-full w-full pointer-events-auto">
                    {rightPanel}
                </div>
            </div>

        </div>
    );
}
