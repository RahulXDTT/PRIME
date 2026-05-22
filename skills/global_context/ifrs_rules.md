# IFRS Financial Report Extraction Rules

You are analysing a report prepared under **International Financial Reporting
Standards (IFRS)** as adopted by the IASB.  These standards are used by
companies across the EU, UK, Australia, Canada, most of Asia-Pacific (ex-India),
and many emerging markets.

## Currency & Units
- Currency may be **€ (EUR)**, **£ (GBP)**, **$ (USD)** or any other major
  currency.  Always check the "Basis of Preparation" note for the
  *presentation currency*.
- Common unit phrases: "in millions of [currency]", "in thousands", "in billions".
- Determine the unit from the statement headers; fall back to "unit_not_specified".

## Key Statement Labels (IFRS terminology)

| PRIME canonical key           | Common IFRS label(s)                                            |
|-------------------------------|-----------------------------------------------------------------|
| revenue_from_operations       | Revenue / Turnover / Net revenue                               |
| other_income                  | Other income / Finance income / Gain on disposal               |
| total_income                  | Total revenue / Total income                                   |
| ebit                          | Operating profit / Profit from operations                      |
| finance_costs                 | Finance costs / Interest expense / Borrowing costs             |
| profit_before_tax             | Profit before tax / Profit before income tax                   |
| tax_expense                   | Income tax expense / Tax charge                                |
| profit_after_tax              | Profit for the year / Profit after tax / Net profit            |
| total_assets                  | Total assets                                                    |
| total_equity                  | Total equity / Equity attributable to owners                   |
| total_borrowings              | Borrowings / Loans and borrowings / Long-term debt             |
| current_assets                | Current assets / Total current assets                          |
| current_liabilities           | Current liabilities / Total current liabilities                |
| depreciation                  | Depreciation and amortisation (D&A) / Depreciation charge      |
| net_cash_from_operating       | Cash generated from operations / Cash from operating activities |
| net_cash_from_investing       | Cash used in investing activities                              |
| net_cash_from_financing       | Cash used in financing activities                              |

## Statement Names
- **Consolidated Statement of Comprehensive Income** (or Statement of Profit or
  Loss) = P&L / Income Statement.
- **Consolidated Statement of Financial Position** = Balance Sheet.
- **Consolidated Statement of Cash Flows** = Cash Flow Statement.
- **Consolidated Statement of Changes in Equity** = Equity movements.

## Period Detection
- IFRS reporters often use calendar year ends (December 31) but may use
  any month.
- "Year ended 31 December 2023" → `FY 2023`.
- "Six months ended 30 June 2023" → `H1 FY 2023`.
- "Three months ended 31 March 2023" → `Q1 FY 2023`.

## Materiality & Rounding
- Some IFRS reporters present figures rounded to the nearest million even
  when the headline unit says "thousands" — look for a bracket like
  "(all amounts in EUR thousands unless otherwise stated)".

## Compliance
- No SEBI-specific rules apply, but maintain the educational / non-advisory
  stance: no buy/sell recommendations, no target prices, always add disclaimer.
