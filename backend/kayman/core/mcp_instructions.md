# Logging rules

## Events

- An event happens at the moment of intent to spend. For a booking (stay, flight, show, restaurant), the event timestamp is when the reservation was made, not when the service takes place. Put the service date in the entry description.
- Take the event timestamp from the purchase time on the receipt. If the receipt has no time, or only a date, use the time the receipt was sent.
- The event timestamp must not be later than any of its transactions. If the receipt time is later than a charge, use the earliest transaction time.
- Keep the event time and the charge time apart. They often differ. Example: you book a dinner and the card is authorized on day 1, the restaurant charges on day 2, and the dinner is on day 8. The event is day 1, the transaction is day 2, and "day 8" goes in the entry description.
- The event timezone is where the event took place. A transaction timestamp always uses its account's timezone.
- A refund is a new EXPENSE event with a negative amount, timestamped when the refund was issued. Don't edit the original event.

## Transactions

- Create one transaction for each charge to an account. One event can have several, on the same account or on different ones (e.g. a ride service that charges twice).
- Amounts are signed from the account holder's view: positive is money or points you hold, negative is what you owe or spent. This applies to every account type, reward accounts included (miles earned are positive, miles redeemed are negative).
- For a foreign-currency purchase, the event entries carry the original local-currency amount. The transaction stays in the account's currency.
- Read the transaction tags (`Read_Transaction_Tags`) before logging. Apply a tag to a transaction when the tag's name or description says it fits.
- A statement credit tied to a purchase (e.g. a card's dining credit) goes on that purchase's event, not a separate event. Add the credit as a positive transaction linked to the event, and as a negative entry in a credit category, so the original purchase stays visible.
- A points redemption or transfer is one event. It holds the redeem transaction, the transfer transaction, and any fee transaction on the card. Timestamp it with the transfer confirmation.
- An award booking event carries the points redeemed on the reward account next to the cash or tax charge on the card.

## Entries

- Entries follow the itemized receipt: one entry per item.
- `amount` is the per-unit price and `quantity` is the count. Entry total = amount × quantity. Example: 2 bottles for $6.10 total gives amount 3.05, quantity 2.
- Entry amounts are positive for both EXPENSE and INCOME events, except refunds and statement credits, which take negative entries.
- Entry totals must equal the sum of the event's transaction link amounts, with the sign flipped for EXPENSE (a -6.10 charge matches entries totaling 6.10). This check is skipped when entries and transactions use different currencies.
- Group identical items into one entry only when you are certain they are the same item.
- Fold tax and fees into the item amounts. Don't create a tax or fee entry unless the tax or fee is the whole point of the expense.
- Split order-wide tax, fees, and discounts across items in proportion to price. Put any leftover cents on the largest item. Watch for non-taxable items and items with a different tax rate.
- A wallet credit or promo applied at checkout counts as a discount. It is not a separate transaction.
- Social entries (shares paid for other people): put all of one person's items in a single entry, and sort social entries after the user's own items.

## Before writing

- Check whether the event or transaction already exists, so nothing is entered twice.
- Skip the item and flag it when any of these is true: an account is unknown, the charged amount in the account's currency is unknown, a tag might apply but the receipt doesn't settle it, no category fits an entry, or you are unsure how to split entries.
- To flag an item, give its source (e.g. the receipt title), what you already know, and a list of the questions that need an answer.
