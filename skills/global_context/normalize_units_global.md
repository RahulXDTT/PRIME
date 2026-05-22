# Global Currency & Unit Normalisation

This file supplements `indian_context/normalize_units.md` for non-Indian reports.

## Supported Currency Symbols

| Symbol | ISO code | Name                  |
|--------|----------|-----------------------|
| $      | USD      | US Dollar             |
| €      | EUR      | Euro                  |
| £      | GBP      | British Pound         |
| ¥      | JPY / CNY| Japanese Yen / Chinese Yuan |
| A$     | AUD      | Australian Dollar     |
| C$     | CAD      | Canadian Dollar       |
| ₹      | INR      | Indian Rupee          |

## Unit Multiplier Phrases (Global)

| Phrase in report                        | Label | Multiplier |
|-----------------------------------------|-------|------------|
| in billions / $ billions / bn           | B     | × 1,000,000,000 |
| in millions / $ millions / mn / mm      | M     | × 1,000,000     |
| in thousands / $ thousands / k          | K     | × 1,000         |
| *(no unit stated)*                      | —     | × 1             |

## Rules
1. Always scan statement headers and the "Basis of Preparation" note for the
   unit multiplier before parsing any number.
2. If two different multipliers appear in the same report, flag a warning and
   use the most common one.
3. Per-share figures (EPS, DPS) are always in base currency units — do NOT
   multiply by the statement multiplier.
4. Indian units (crore = 10 million, lakh = 100,000) are never used in
   non-Indian reports.
5. Report all extracted values in the **original reported unit/currency** —
   do not convert across currencies.
