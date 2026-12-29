import EmptyState from "@/components/ui/EmptyState"
import ErrorState from "@/components/ui/ErrorState"
import LoadingState from "@/components/ui/LoadingState"
import WakingNote from "@/components/ui/WakingNote"

export type LoadStatus = "loading" | "ready" | "error"

// What a product list shows when it has no products to show
export default function CatalogStatus({ status, emptyTitle }: { status: LoadStatus; emptyTitle: string }) {
    return (
        <div className="max-w-3xl mx-auto px-6 py-24">
            {status === "loading" ? (
                <><LoadingState title="Loading products" rows={4} /><WakingNote /></>
            ) : status === "error" ? (
                <ErrorState
                    title="We couldn't load the products"
                    message="Please check your connection and try again."
                    onRetry={() => window.location.reload()}
                />
            ) : (
                <EmptyState title={emptyTitle} message="Have a look at the full collection instead." actionHref="/shopping" actionLabel="Browse everything" />
            )}
        </div>
    )
}
