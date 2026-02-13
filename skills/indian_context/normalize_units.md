# Normalize Units (India-first)

## Goal
Normalize all money and quantity units consistently across extraction, computation, and reporting.

## INR Conventions
- Use ₹ for Indian Rupees.
- Prefer Indian number system for display: Lakh, Crore.
- When showing large values, present BOTH:
  1) raw number
  2) normalized label (₹ Cr or ₹ L)

## Unit Definitions
- 1 Lakh (L) = 100,000
- 1 Crore (Cr) = 10,000,000
- 1 Million (M) = 1,000,000
- 1 Billion (B) = 1,000,000,000

## Allowed Unit Tokens
- ₹, INR, Rs, Rupees
- L, Lakh, Lakhs
- Cr, Crore, Crores
- Mn, Million, M
- Bn, Billion, B

## Normalization Rules
- If a figure is labeled ₹ in Crores, multiply by 10,000,000
- If a figure is labeled ₹ in Lakhs, multiply by 100,000
- If a figure is labeled Million or Billion, convert using definitions above

## Reporting Format
- Use ₹ Cr or ₹ L
- Prefer 2 decimal places
- Always mention the unit near the number

## Ambiguity Handling
- If unit is missing, do NOT guess
- Label as "unit not specified"
