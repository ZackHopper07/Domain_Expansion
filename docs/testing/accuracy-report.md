# Accuracy test results

Run on **2026-12-08 05:28 UTC** against `http://localhost:8000` with `backend/scripts/accuracy_check.py`.

18 well-known registered domains and 12 made-up names (which should be free) were searched on PriceMyDomain. Each answer was compared with the registrars' own availability checks (NameSilo, Dynadot), and each first-year and renewal price with the registrar's own figure: the price NameSilo and Dynadot quote for that exact name, and a fresh download of Porkbun's price list.

## Summary

| Check | Result | Accuracy |
|---|---|---|
| Availability matches what it should be | 30/30 | 100.0% |
| Availability agrees with NameSilo's own check | 30/30 | 100.0% |
| Availability agrees with Dynadot's own check | 30/30 | 100.0% |
| Prices match the registrar's own figure | 72/72 | 100.0% |

## Availability

| Domain | Expected | PriceMyDomain | NameSilo | Dynadot | |
|---|---|---|---|---|---|
| google.com | registered | **registered** | registered | registered | ✅ |
| wikipedia.org | registered | **registered** | registered | registered | ✅ |
| github.com | registered | **registered** | registered | registered | ✅ |
| amazon.com | registered | **registered** | registered | registered | ✅ |
| microsoft.com | registered | **registered** | registered | registered | ✅ |
| apple.com | registered | **registered** | registered | registered | ✅ |
| netflix.com | registered | **registered** | registered | registered | ✅ |
| cloudflare.com | registered | **registered** | registered | registered | ✅ |
| nytimes.com | registered | **registered** | registered | registered | ✅ |
| stackoverflow.com | registered | **registered** | registered | registered | ✅ |
| mozilla.org | registered | **registered** | registered | registered | ✅ |
| python.org | registered | **registered** | registered | registered | ✅ |
| debian.org | registered | **registered** | registered | registered | ✅ |
| bbc.co.uk | registered | **registered** | registered | registered | ✅ |
| openai.com | registered | **registered** | registered | registered | ✅ |
| google.dev | registered | **registered** | registered | registered | ✅ |
| x.ai | registered | **registered** | registered | registered | ✅ |
| getdomain.xyz | registered | **registered** | registered | registered | ✅ |
| pmd-acc-192236-0.com | available | **available** | available | available | ✅ |
| pmd-acc-192236-1.net | available | **available** | available | available | ✅ |
| pmd-acc-192236-2.org | available | **available** | available | available | ✅ |
| pmd-acc-192236-3.xyz | available | **available** | available | available | ✅ |
| pmd-acc-192236-4.app | available | **available** | available | available | ✅ |
| pmd-acc-192236-5.dev | available | **available** | available | available | ✅ |
| pmd-acc-192236-6.ai | available | **available** | available | available | ✅ |
| pmd-acc-192236-7.co.uk | available | **available** | available | available | ✅ |
| pmd-acc-192236-8.online | available | **available** | available | available | ✅ |
| pmd-acc-192236-9.store | available | **available** | available | available | ✅ |
| pmd-acc-192236-10.tech | available | **available** | available | available | ✅ |
| pmd-acc-192236-11.shop | available | **available** | available | available | ✅ |

## Prices

| Domain | Registrar | Price | PriceMyDomain | Registrar's own figure | |
|---|---|---|---|---|---|
| pmd-acc-192236-0.com | Porkbun | 1st yr | $11.81 | $11.81 (price list) | ✅ |
| pmd-acc-192236-0.com | Porkbun | renew | $11.81 | $11.81 (price list) | ✅ |
| pmd-acc-192236-0.com | NameSilo | 1st yr | $19.99 | $19.99 (name check) | ✅ |
| pmd-acc-192236-0.com | NameSilo | renew | $19.99 | $19.99 (name check) | ✅ |
| pmd-acc-192236-0.com | Dynadot | 1st yr | $11.62 | $11.62 (name check) | ✅ |
| pmd-acc-192236-0.com | Dynadot | renew | $11.62 | $11.62 (name check) | ✅ |
| pmd-acc-192236-1.net | Porkbun | 1st yr | $12.52 | $12.52 (price list) | ✅ |
| pmd-acc-192236-1.net | Porkbun | renew | $12.52 | $12.52 (price list) | ✅ |
| pmd-acc-192236-1.net | NameSilo | 1st yr | $15.95 | $15.95 (name check) | ✅ |
| pmd-acc-192236-1.net | NameSilo | renew | $15.95 | $15.95 (name check) | ✅ |
| pmd-acc-192236-1.net | Dynadot | 1st yr | $12.52 | $12.52 (name check) | ✅ |
| pmd-acc-192236-1.net | Dynadot | renew | $12.52 | $12.52 (name check) | ✅ |
| pmd-acc-192236-2.org | Porkbun | 1st yr | $7.98 | $7.98 (price list) | ✅ |
| pmd-acc-192236-2.org | Porkbun | renew | $11.84 | $11.84 (price list) | ✅ |
| pmd-acc-192236-2.org | NameSilo | 1st yr | $10.79 | $10.79 (name check) | ✅ |
| pmd-acc-192236-2.org | NameSilo | renew | $14.99 | $14.99 (name check) | ✅ |
| pmd-acc-192236-2.org | Dynadot | 1st yr | $7.99 | $7.99 (name check) | ✅ |
| pmd-acc-192236-2.org | Dynadot | renew | $11.64 | $11.64 (name check) | ✅ |
| pmd-acc-192236-3.xyz | Porkbun | 1st yr | $2.04 | $2.04 (price list) | ✅ |
| pmd-acc-192236-3.xyz | Porkbun | renew | $14.21 | $14.21 (price list) | ✅ |
| pmd-acc-192236-3.xyz | NameSilo | 1st yr | $2.79 | $2.79 (name check) | ✅ |
| pmd-acc-192236-3.xyz | NameSilo | renew | $17.29 | $17.29 (name check) | ✅ |
| pmd-acc-192236-3.xyz | Dynadot | 1st yr | $2.04 | $2.04 (name check) | ✅ |
| pmd-acc-192236-3.xyz | Dynadot | renew | $14.45 | $14.45 (name check) | ✅ |
| pmd-acc-192236-4.app | Porkbun | 1st yr | $8.75 | $8.75 (price list) | ✅ |
| pmd-acc-192236-4.app | Porkbun | renew | $14.93 | $14.93 (price list) | ✅ |
| pmd-acc-192236-4.app | NameSilo | 1st yr | $10.99 | $10.99 (name check) | ✅ |
| pmd-acc-192236-4.app | NameSilo | renew | $16.99 | $16.99 (name check) | ✅ |
| pmd-acc-192236-4.app | Dynadot | 1st yr | $8.0 | $8.0 (name check) | ✅ |
| pmd-acc-192236-4.app | Dynadot | renew | $14.5 | $14.5 (name check) | ✅ |
| pmd-acc-192236-5.dev | Porkbun | 1st yr | $8.75 | $8.75 (price list) | ✅ |
| pmd-acc-192236-5.dev | Porkbun | renew | $12.87 | $12.87 (price list) | ✅ |
| pmd-acc-192236-5.dev | NameSilo | 1st yr | $10.99 | $10.99 (name check) | ✅ |
| pmd-acc-192236-5.dev | NameSilo | renew | $14.99 | $14.99 (name check) | ✅ |
| pmd-acc-192236-5.dev | Dynadot | 1st yr | $8.0 | $8.0 (name check) | ✅ |
| pmd-acc-192236-5.dev | Dynadot | renew | $12.5 | $12.5 (name check) | ✅ |
| pmd-acc-192236-6.ai | Porkbun | 1st yr | $82.7 | $82.7 (price list) | ✅ |
| pmd-acc-192236-6.ai | Porkbun | renew | $82.7 | $82.7 (price list) | ✅ |
| pmd-acc-192236-6.ai | NameSilo | 1st yr | $99.99 | $99.99 (name check) | ✅ |
| pmd-acc-192236-6.ai | NameSilo | renew | $99.99 | $99.99 (name check) | ✅ |
| pmd-acc-192236-6.ai | Dynadot | 1st yr | $85.6 | $85.6 (name check) | ✅ |
| pmd-acc-192236-6.ai | Dynadot | renew | $85.6 | $85.6 (name check) | ✅ |
| pmd-acc-192236-7.co.uk | Porkbun | 1st yr | $4.37 | $4.37 (price list) | ✅ |
| pmd-acc-192236-7.co.uk | Porkbun | renew | $5.66 | $5.66 (price list) | ✅ |
| pmd-acc-192236-7.co.uk | NameSilo | 1st yr | $6.49 | $6.49 (name check) | ✅ |
| pmd-acc-192236-7.co.uk | NameSilo | renew | $6.49 | $6.49 (name check) | ✅ |
| pmd-acc-192236-7.co.uk | Dynadot | 1st yr | $6.08 | $6.08 (name check) | ✅ |
| pmd-acc-192236-7.co.uk | Dynadot | renew | $6.08 | $6.08 (name check) | ✅ |
| pmd-acc-192236-8.online | Porkbun | 1st yr | $1.96 | $1.96 (price list) | ✅ |
| pmd-acc-192236-8.online | Porkbun | renew | $28.84 | $28.84 (price list) | ✅ |
| pmd-acc-192236-8.online | NameSilo | 1st yr | $2.99 | $2.99 (name check) | ✅ |
| pmd-acc-192236-8.online | NameSilo | renew | $38.5 | $38.5 (name check) | ✅ |
| pmd-acc-192236-8.online | Dynadot | 1st yr | $2.5 | $2.5 (name check) | ✅ |
| pmd-acc-192236-8.online | Dynadot | renew | $29.64 | $29.64 (name check) | ✅ |
| pmd-acc-192236-9.store | Porkbun | 1st yr | $2.57 | $2.57 (price list) | ✅ |
| pmd-acc-192236-9.store | Porkbun | renew | $43.77 | $43.77 (price list) | ✅ |
| pmd-acc-192236-9.store | NameSilo | 1st yr | $5.19 | $5.19 (name check) | ✅ |
| pmd-acc-192236-9.store | NameSilo | renew | $58.99 | $58.99 (name check) | ✅ |
| pmd-acc-192236-9.store | Dynadot | 1st yr | $2.5 | $2.5 (name check) | ✅ |
| pmd-acc-192236-9.store | Dynadot | renew | $43.02 | $43.02 (name check) | ✅ |
| pmd-acc-192236-10.tech | Porkbun | 1st yr | $6.99 | $6.99 (price list) | ✅ |
| pmd-acc-192236-10.tech | Porkbun | renew | $50.98 | $50.98 (price list) | ✅ |
| pmd-acc-192236-10.tech | NameSilo | 1st yr | $8.99 | $8.99 (name check) | ✅ |
| pmd-acc-192236-10.tech | NameSilo | renew | $68.99 | $68.99 (name check) | ✅ |
| pmd-acc-192236-10.tech | Dynadot | 1st yr | $6.64 | $6.64 (name check) | ✅ |
| pmd-acc-192236-10.tech | Dynadot | renew | $52.65 | $52.65 (name check) | ✅ |
| pmd-acc-192236-11.shop | Porkbun | 1st yr | $2.06 | $2.06 (price list) | ✅ |
| pmd-acc-192236-11.shop | Porkbun | renew | $31.41 | $31.41 (price list) | ✅ |
| pmd-acc-192236-11.shop | NameSilo | 1st yr | $2.99 | $2.99 (name check) | ✅ |
| pmd-acc-192236-11.shop | NameSilo | renew | $38.99 | $38.99 (name check) | ✅ |
| pmd-acc-192236-11.shop | Dynadot | 1st yr | $1.49 | $1.49 (name check) | ✅ |
| pmd-acc-192236-11.shop | Dynadot | renew | $32.32 | $32.32 (name check) | ✅ |

## Notes

- n/a means that registrar doesn't sell the extension, or its check didn't answer.
- Prices are in US dollars, before tax and optional coupon codes.
