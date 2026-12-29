# Decision log

Why things are the way they are. Newest day first. Numbers were measured, and the method is given.

## 29 December 2026: the next assistant (built behind a switch, old one still live)

### What a chat turn does today
- **Measured** with a scripted model, so it shows the flow and not answer quality: a product search makes seven model calls in a row, and "hi" makes five. The classifier runs twice, and it is always told "no products shown yet", because products shown are saved only on a route the shop does not use.

### One shopping agent, one stylist, facts guarded by code
- **Alternatives:** repair the chain; a router with fixed workflows; a supervisor with specialist agents.
- **Decision:** one agent that picks from about nine tools and answers. Follow-ups and mixed requests ("the second one in M, and can I return it?") are where fixed routes break. A supervisor adds handovers that one shop with one conversation does not need.
- **Stylist:** the one specialist. Whether a top, bottom and outer layer work together depends on shade, cut, pattern and formality at once, which rules cannot judge: bright yellow with royal blue clashes, pale yellow with navy does not. It sees the shortlists for all slots together, picks whole outfits, and may ask once for something more specific.
- **Taste comes from the shopper,** in this order: this message, the occasion, the conversation, the saved profile. When it is unknown, show three clearly different outfits rather than ask a questionnaire.
- **Code owns the facts:** prices, sizes, stock and budget are compared with the database, not checked by a second model. Shoppers confirm anything that touches the cart or money.
- **From data, not photos:** the 1,933 products share 19 main photos, so the stylist reads colour codes, cut, pattern and dress code.
- **Today's builder** picks each slot on its own (first search result within that slot's budget), then checks for clashes and shows the outfit anyway.

### Our own loop, plain functions
- **Alternatives:** LangGraph, the OpenAI Agents SDK, tools over MCP.
- **Decision:** a small loop of our own. Chats finish in seconds and history is already in Postgres, so a framework for pausing and resuming would repeat what exists. It also lets LiteLLM (about 180 MB) go later.
- **Revisit:** if the tools pass about 20, if separate teams own parts of it, or if the models tested choose tools badly. The fallback is a router over the same functions.

### How it will be judged
- The same benchmark runs on both versions, and the new one replaces the old one only if it wins. Outfits are compared blind, against a described shopper. With 10 follow-up conversations, one answer moves the score by 10 points, so this is a safety check and not proof.

### Five tools were enough
- **Planned:** about nine. **Built:** search, outfit, size chart, orders, and reply.
- **Why:** the shop already saved every product it showed with the chat history, and the old assistant never read it. Those products now go into the prompt in order, with live price and stock, so "the cheapest of those, in M?" takes one model call and no lookup. The four policies are about 100 words, so they sit in the prompt too. Cart and checkout are fields of the reply, because they are something to offer the shopper and not something to look up.
- **The guest's cart is left out on purpose:** the server does not know what a guest added outside the chat, so the assistant links to the bag instead of describing it.

### A reply is checked before the shopper sees it
- **Decision:** the model has to answer through `reply`, and code compares products, sizes, quantities and every euro amount with what the tools returned. A wrong reply goes back to the model with the reason. After four model calls the shopper gets the products without the model's words.
- **Found by a test:** the guard's own error message repeated the invented price, which made the same lie count as "known" on the second try. Error messages are now kept apart from facts.
- **Limits:** the check knows which prices are real, not which product a sentence means, and a number the shopper typed may be repeated. Sizes are checked for the cart button, not in the text. The card, the cart and the checkout always use the real price and stock.
- **Reviewed:** a second model looked for faults before any real use and found twelve, such as the stylist's own comment reaching the shopper unchecked, and the benchmark counting a dead model as a pass.

### Price and stock from the checkout's own table
- **Decision:** the search joins the index (what a product is) with the table the checkout uses (price, sizes left), in one query. The index kept its own copy of the stock, which never changed after a sale.
- **Trade-off:** the AI core now reads a Django table directly. Both share one database, and a call to Django for every search would be slower.

### Measure the old assistant first
- **Decision:** 50 requests, written before the new assistant existed, run against a real AI core with real models. Code scores them against the catalogue file: type, colour, price, size in stock, budget, the right product in the cart, and no price that comes from nowhere.
- **Why no model as judge:** a judge makes mistakes of its own, and "is this under 60 euros" needs no opinion. The cost is that taste is not scored; outfits are compared by people, blind.
- **Where:** a GitHub job, started by adding the `benchmark` label to a pull request. The model key stays a GitHub secret, and each run uses its own empty shop, so live data is never touched.
- **Limit:** the same person wrote the test and the assistant, and one run varies by a few cases.

## 29 December 2026: three repairs to the current chat

### The chat never starts a payment
- **Found:** each "checkout" message opened a new Stripe session and reserved the stock again for about 30 minutes, on the classifier's word alone.
- **Decision:** the chat links to the checkout page, and only a click there starts a payment. It shows no total, because a guest's server cart misses items added outside the chat.

### No crash when the verifier is unhappy
- **Found:** a "retry" verdict called a function that does not exist, so the shopper saw "Something went wrong".
- **Decision:** remove the retry. It had never worked.

### One shopper no longer freezes the others
- **Found:** turning a message into search filters blocked the whole server while waiting for the model, and its backup needed an OpenAI key the project does not have.
- **Decision:** wait without blocking, and search with the shopper's own words if the model fails. Database lookups still block, but briefly.

## 29 December 2026: putting it online

### Render, described in one file
- **Decision:** `render.yaml` describes both services, and secrets are typed into Render's own page. The shared service key is generated there and passed between the services, so nobody has to handle it except once for Vercel.
- **Rehearsed:** built and started both services from clean installs against an empty database before the first deploy.
- **Trade-off:** the free plan sleeps after 15 idle minutes, so the first visitor waits about a minute.

### Fit the AI core into 512 MB
- **Found:** it reached 511 MB after its first request, and Render stops a service at 512. The error reporter was importing every AI library installed, including five the code never uses.
- **Decision:** remove the unused libraries and turn that behaviour off. Memory levels off at about 405 MB over 32 requests. LiteLLM alone takes about 180 MB, so it is the next thing to cut if this gets tight.

### Pin the versions
- **Found:** the AI core accepted any newer version of its libraries, so a deploy could break without a code change. It also relied on `tenacity` only because LangChain happened to install it.
- **Decision:** pin the versions the tests ran with, and declare `tenacity`.

### Never lose live stock to a deploy
- **Decision:** the catalogue loads only into an empty shop, in one transaction. The search index is rebuilt on every deploy, so it always matches the catalogue file.

### A receipt must not hold up a payment
- **Found:** receipts are sent inside the Stripe webhook with no timeout, and free Render services cannot send email, so every paid order would have hung. A failed email was also recorded as sent.
- **Decision:** a 10-second limit, no attempt when email is not set up, and "sent" only when it was. Stripe can email its own receipts.

### Error reports without personal data
- **Decision:** Sentry gets no request bodies, variables or service key. Checked by sending a real failure to a local receiver and searching it for the key, the shopper's token and the chat text.

## 29 December 2026: who may see an order

### Dashboard built from what already exists
- **Found:** every section showed the same invented orders, clothes and style analysis to every shopper, and the heart buttons saved nothing.
- **Decision:** the closet is what the shopper bought, the wishlist and outfits are lists of product slugs, and the style profile is counted from both. Names, prices, photos and stock are always read live, so they cannot go stale.
- **Trade-off:** the wishlist and saved outfits live in the browser, so they do not follow the shopper to another device. Storing them per account needs a backend table and endpoint.

### Identity comes from a signed token, never from the request
- **Found:** anyone could read a shopper's orders and address by sending their email or user ID. An unknown email on `/tools/orders.list` returned every order in the shop. The assistant had the same hole, because it passed on whatever user ID the browser sent.
- **Decision:** Django verifies the Clerk token's signature and takes the user from it. The assistant forwards the shopper's token and does not decide who they are. The check is in one function, `_orders_visible_to`.
- **Guests:** the payment reference opens that one order. It is long and random, so it works like a receipt number that cannot be guessed.

- **Checkout too:** starting a checkout for an account needs that account's token. Before, a claimed user ID could open someone's saved cart or put orders in their history.

### Make the AI core private
- **Found:** anyone could call the AI core directly, name any user, read chat history and profiles, and spend money on models.
- **Decision:** one chain of trust. The frontend's server checks the Clerk session and sets the user ID itself. The AI core accepts only that server, by shared key. Django requires proof for any account a request names: that shopper's token, or the shared key.
- **Alternative:** verify Clerk tokens in the AI core too. That repeats the check in a second language stack and still leaves its debug and try-on routes open.
- **Trade-off:** every message passes through the frontend's server, which limits photo uploads for try-on to a few megabytes on Vercel.

### Limit what a visitor can spend
- **Decision:** 20 messages a minute per visitor and 500 a day for the whole demo, counted in Redis when there is one. The monthly limit on the OpenRouter key is the hard stop, because no bug in this code can get past it.

### Safe unless told otherwise
- **Found:** Django's debug mode was on by default, so forgetting one variable on the server would have shown stack traces and settings to visitors and switched off the HTTPS check. The database setting that requires encryption was also being overwritten.
- **Decision:** debug is off unless `DEBUG=True` is set. Virtual try-on, the most expensive call, has its own limit of 20 a day and only loads images from the catalogue's own host.

### Never let the browser set a price
- **Found in review:** shipping used the country and weight the browser sent, so a shopper could pay the German rate for a parcel to Brazil. The checkout button always sent a weight of 0.
- **Decision:** Stripe only offers countries in the zone that was priced, and weight is counted at 400 g per item until the catalogue stores real weights.

### Let the database enforce "reserve once"
- **Found in review:** two simultaneous requests with one idempotency key reserved the stock twice, and the paid order listed every item twice. The cache that should prevent this is separate in each server process.
- **Decision:** a unique constraint on session, variant and size. It holds however many processes run.

### Remove the old payment endpoints instead of securing them
- **Found:** `save-order` let anyone add items to a checkout before it was paid. `create-payment-intent` charged whatever amount the browser sent. `send-invoice-email` sent any attachment to anyone from the shop's address.
- **Decision:** delete them. Hosted Stripe Checkout had already replaced the only page that used them, and nothing links to that page. Code that does not exist cannot be attacked.

## 28 December 2026: getting the core flow to run from an empty database

### Charge for the whole cart
- **Found:** `create_checkout_session` reserved stock inside a loop but built Stripe's line items after it, so only the last item was charged. In the test, a €180 cart of three items was charged €80. Present since stock reservation was added (`ae99817`, 7 December 2025).
- **Decision:** one helper, `_reserve_items`, builds the charge, the stock reservation and the order snapshot from the same loop, so they cannot disagree.

### Restore the lost webhook logic
- **Found:** commit `e0bf7ca` (17 January 2026) replaced most of the Stripe webhook with comments such as `# ... (rest of logic) ...`. Paid orders got no items, address, tax or receipt, and refunds were ignored.
- **Decision:** recover the behaviour from git history but rewrite it as `payments/fulfilment.py`. A plain revert would have been wrong: stock is now reserved at checkout, and the old webhook would have subtracted it again.
- **Lesson:** nothing failed when 400 lines disappeared, because `payments/tests.py` was empty. It now has 26 tests; 17 of the first 19 fail on the old code.

### Reserve stock at checkout, and always give it back
- **Alternatives:** subtract stock only after payment. Simpler, but two shoppers can pay for the last item.
- **Decision:** reserve at checkout and return the stock if Stripe fails, the session expires or a delayed payment is declined. Sessions expire after 31 minutes (Stripe's minimum is 30).
- **Trade-off:** an abandoned checkout holds stock for up to 31 minutes, and the webhook endpoint must subscribe to the expiry event.

### Let Stripe retry
- **Found:** an event was recorded as "seen" before it was processed, so if processing failed, the retry was dropped as a duplicate and the order was lost. Events older than 5 minutes were also refused, which rejects genuine retries, for example after a host cold start.
- **Decision:** record the event in the same transaction as its effects, and return 500 on failure. The 5-minute event-age check is gone. Replay protection stays, because Stripe signs each delivery attempt with a new timestamp and the library rejects old signatures.

### Index what the product actually is
- **Found:** the text embedded for search read the wrong field names and fell back to defaults. All 1,933 products were indexed as brand "Unknown" and material "cotton", with no colour; 832 have cotton in their material. The true values did appear in the description, so the text contradicted itself rather than lacking the facts.
- **Also found:** the index had no sizes or brand, so the verifier's size check had nothing to compare with and brand filters matched nothing.
- **Decision:** read the catalogue's real fields and leave a missing fact out instead of guessing. The effect on search quality is not measured yet; the benchmark on 30 December will do that.

### One slug per product
- **Found:** the assistant linked to the catalogue's `groupSlug`, while Django serves a slug made from the product ID, so product links returned 404.
- **Decision:** the index uses Django's rule. `groupSlug` could not be the shared key: 1,933 products have only 1,927 distinct values.

### No approximate vector index yet
- **Found:** the existing index was built for L2 distance while every query uses cosine, so Postgres could never use it.
- **Decision:** drop it and scan exactly. A filtered query over 1,933 products took 15 ms locally. An approximate index combined with filters can miss matches.
- **Revisit:** when the scan is visible in response times.

### Declare every dependency
- **Found:** the AI core could not start from a clean install, because `replicate` and `Pillow` were never listed. `scipy` and `rapidfuzz` were missing too, which switched features off silently.
- **Decision:** list them, and check by installing into an empty environment.

## Known and not fixed yet
- The search index keeps the catalogue file's stock numbers, and sales never update them. The assistant can suggest a sold-out size; checkout uses live stock and refuses it.
- Collaborative filtering imports the Django project from inside the AI core, which cannot work once the two are deployed separately.
- The catalogue has no shoes, but the outfit builder looks for tops, bottoms and shoes.
