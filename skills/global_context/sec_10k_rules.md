# SEC 10-K / 10-Q Extraction Rules

You are analysing a US SEC filing (Form 10-K annual report or 10-Q quarterly report).
These filings follow **US GAAP** accounting standards and are filed with the
US Securities and Exchange Commission (SEC).

## Currency & Units
- Currency is **USD ($)** unless explicitly stated otherwise.
- Figures are most commonly in **millions** ($ M) or **thousands** ($ K).
  Look for header phrases like "in millions, except per share data" or "in thousands".
- Do NOT assume crores or lakhs — these are Indian units, not used in SEC filings.

## Key Statement Labels (may differ from Indian reports)

| PRIME canonical key           | Common US GAAP label(s)                                     |
|-------------------------------|--------------------------------------------------------------|
| revenue_from_operations       | Net revenues / Net sales / Total revenues                   |
| other_income                  | Other income (expense), net / Non-operating income          |
| total_income                  | Total revenues / Total net revenues                         |
| ebit                          | Operating income / Income from operations                   |
| finance_costs                 | Interest expense / Interest and debt expense                |
| profit_before_tax             | Income before income taxes / Pre-tax income                 |
| tax_expense                   | Provision for income taxes / Income tax expense             |
| profit_after_tax              | Net income / Net earnings                                   |
| total_assets                  | Total assets                                                |
| total_equity                  | Total stockholders' equity / Total shareholders' equity     |
| total_borrowings              | Long-term debt / Total debt / Notes payable                 |
| current_assets                | Total current assets                                        |
| current_liabilities           | Total current liabilities                                   |
| depreciation                  | Depreciation and amortization (D&A)                         |
| net_cash_from_operating       | Net cash provided by operating activities                   |
| net_cash_from_investing       | Net cash used in investing activities                       |
| net_cash_from_financing       | Net cash used in financing activities                       |

## Period Detection
- Fiscal year end varies by company (e.g., Apple: September, Microsoft: June).
- Report period is typically labelled "Year ended [Month DD, YYYY]" or
  "Fiscal year [YYYY]".
- Normalise to `FY YYYY` format based on the fiscal year end year.
- Quarterly periods: "Three months ended [Month DD, YYYY]" → `Q[N] FY YYYY`.

## Common SEC Patterns
- Consolidated Statements of Operations = P&L / Income Statement.
- Consolidated Balance Sheets = Balance Sheet.
- Consolidated Statements of Cash Flows = Cash Flow Statement.
- Notes to Financial Statements contain supplemental detail — prefer
  statement figures for primary extraction.
- 10-Q: Pick the most recent quarter and year-to-date figures; prefer
  year-to-date for annual comparisons.

## Compliance
- SEBI compliance rules do not apply to SEC filings, but maintain the same
  educational / non-advisory stance: no buy/sell recommendations.
- Note: SEC filings are public documents — cite the specific exhibit / page
  when possible.
