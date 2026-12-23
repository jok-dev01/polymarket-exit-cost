# Cost of getting out of a Polymarket position

The price on the screen only holds for a small trade. This repo sells a full position into recorded Polymarket order books and counts the cash that comes back.

![Cash back from $1,000](exit_cost.png)

## Selling everything at once

Cents back per $1 of position, middle event of each type.

| Market | Events | $1,000 | $5,000 | $10,000 |
|---|---|---|---|---|
| World Cup, who wins | 2 | 99.2 | 98.5 | 97.4 |
| UFC, who wins | 7 | 98.4 | 96.9 | 95.7 |
| NBA, who wins | 6 | 97.9 | 96.4 | 94.8 |
| Bitcoin 5-min, December | 282 | 93.9 | 77.5 | 60.6 |
| Baseball, who wins | 15 | 93.8 | 87.9 | 82.9 |
| NBA, point spread | 8 | 92.1 | 80.0 | 68.8 |
| Baseball, run spread | 15 | 87.6 | 74.4 | 63.7 |
| NBA, total points | 8 | 87.2 | 70.4 | 59.7 |
| Bitcoin 5-min, June | 287 | 84.9 | 54.1 | 37.8 |
| Baseball, total runs | 15 | 81.0 | 66.0 | 56.0 |
| Counter-Strike, who wins | 49 | 66.2 | 30.1 | 18.3 |
| Weather, New York (July) | 3 | 58.8 | 25.9 | 14.7 |
| Weather, world cities (Dec) | 9 | 44.1 | 10.8 | 5.4 |

One market per event, the most traded one. Book taken every 5 minutes (every minute for 5-minute Bitcoin). Both sides are sold and averaged, best bid first. Moments with a spread above 10¢ or a price outside 10¢ to 90¢ are skipped.

## Selling in pieces

Same thing, but the position goes in 6 equal pieces over 25 minutes. Cents back per $1, $5,000 position.

| Market | Events | At once | Pieces, bids never come back | Pieces, bids come back | Price move in 25 min |
|---|---|---|---|---|---|
| World Cup, who wins | 2 | 99.2 | 99.2 | 99.2 | 22.1¢ |
| UFC, who wins | 7 | 98.3 | 98.1 | 98.3 | 0.7¢ |
| NBA, who wins | 6 | 96.5 | 98.0 | 98.1 | 13.3¢ |
| Baseball, who wins | 15 | 89.5 | 94.3 | 94.8 | 13.4¢ |
| NBA, point spread | 8 | 80.6 | 90.1 | 91.4 | 15.9¢ |
| Baseball, run spread | 15 | 77.5 | 83.4 | 83.7 | 14.8¢ |
| Baseball, total runs | 15 | 74.7 | 83.3 | 83.3 | 13.3¢ |
| NBA, total points | 8 | 72.3 | 84.5 | 87.1 | 12.6¢ |
| Counter-Strike, who wins | 48 | 36.6 | 59.0 | 70.0 | 12.3¢ |
| Weather, New York (July) | 3 | 26.1 | 41.9 | 62.6 | 2.0¢ |
| Weather, world cities (Dec) | 9 | 10.8 | 21.4 | 49.3 | 1.9¢ |

![Selling $5,000](sell_slowly.png)

Pieces help a lot in thin markets and do almost nothing in UFC or the World Cup final. Price moves are taken out of the table. The last column is how far the price goes on average while waiting, up or down, and in most sports that is more than what the pieces save.

## Limits

- Each sport is one or two days and some groups are tiny (2 World Cup games, 3 New York weather days).
- All of it is from before NEX (14 December 2026). The new exchange may look different.
- Contracts with no bid left count as $0. This hits weather the most.
- No fees.
- The recorded book does not react to these sales. A real one would.
- The second test needs bids and asks at all 6 moments, so a few numbers differ from the first table. 5-minute Bitcoin is left out because it is too short.

## Files

- `exit_cost.py`, `results.csv`, `results_by_event.csv`: selling at once.
- `sell_slowly.py`, `sell_slowly.csv`, `sell_slowly_by_event.csv`: selling in pieces.

```
git clone https://github.com/marketlenstrade/polymarket-historical-data
pip install -r requirements.txt
python exit_cost.py polymarket-historical-data
python sell_slowly.py polymarket-historical-data
```

Order books: [Marketlens](https://github.com/marketlenstrade/polymarket-historical-data), CC BY 4.0. No raw data is copied here.
