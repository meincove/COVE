// frontend/src/app/api/agent-dev/query-stream/route.ts
/**
 * Week 6: Streaming proxy for real-time thinking progress
 * Proxies POST SSE stream from AI core to browser
 */

import { NextRequest } from 'next/server';
import { aiCore } from '@/lib/server';

/** The chat reads errors as stream events, not HTTP statuses. */
function errorEvent(message: string) {
    return new Response(`event: error\ndata: ${JSON.stringify({ message })}\n\n`, {
        headers: { 'Content-Type': 'text/event-stream' },
    });
}

export async function POST(request: NextRequest) {
    try {
        const response = await aiCore(request, '/ai/agent/query-stream', await request.json());

        if (response.status === 429) {
            return errorEvent((await response.json()).detail);
        }
        if (!response.ok) {
            throw new Error(`AI core returned ${response.status}`);
        }

        // Pass through the SSE stream
        return new Response(response.body, {
            headers: {
                'Content-Type': 'text/event-stream',
                'Cache-Control': 'no-cache',
                'Connection': 'keep-alive',
                'X-Accel-Buffering': 'no', // Disable nginx buffering
            },
        });

    } catch (error: any) {
        console.error('Streaming proxy error:', error);

        return errorEvent('Something went wrong');
    }
}
