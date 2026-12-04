# Screenshot index (proof per milestone)

83 images. **App** shots are real screenshots of Kifaro running in Chrome (phone size 390 px, desktop 1440 px).
**Code** shots show key code with the same line numbers as the source files and the appendix PDF.
**Terminal** shots show test, coverage and accessibility results.

**Where they help:**
- **Criterion C:** the code shots of algorithms, next to your flowcharts.
- **Criterion D:** the code shots, plus validation and error screens as evidence of techniques and testing.
- **Criterion E:** app shots against each success criterion.
- **Video:** use the app shots as a checklist.

Pick a few: the word limit doesn't count images, but examiners reward relevance, not volume.

## Most useful for Criterion D (top 12)
| Image | Shows |
|---|---|
| M6_code-merge-sort | Hand-written stable merge sort, O(n log n) (SC9) |
| M5_code-forecast-two-methods | Two forecasting strategies (SC7) |
| M5_code-forecast-backtest | Choosing a method by mean absolute error (SC7) |
| M5_code-greedy-allocation | Greedy proportional cuts with floors (SC11) |
| M3_code-alert-engine-check | Threshold alerts, fixed costs, no repeats (SC6) |
| M1_code-sql-alerts-unique-and-view | UNIQUE constraint + VIEW with JOIN/GROUP BY |
| M2_code-money-parse | Exact money (integer paisa) + validation (SC1) |
| M7_code-undo-stack | Stack data structure and why (E3) |
| M7_code-offline-sync-api | Idempotent sync with client_uuid (E5) |
| M2_add-transaction-live-validation-mobile | Invalid data rejected with friendly messages |
| M3_server-confirm-over-budget-mobile | Over-budget confirmation (SC6 at 100%) |
| M8_terminal-coverage | 257 tests, 94% coverage |

## By milestone
| Milestone | App screenshots | Code / terminal screenshots |
|---|---|---|
| **M1** skeleton, accounts, PWA | register-step1, register-validation-errors, login-required-redirect, install-help-iphone, account-settings | code-sql-schema-categories, code-sql-alerts-unique-and-view, code-password-hashing, code-security-headers, code-service-worker-fetch, code-install-button |
| **M2** transactions, categories (SC1, SC2) | add-transaction-live-validation, transactions-list, categories-list, category-duplicate-rejected, category-delete-asks-where-to-move, tailor-questionnaire-step2 | code-money-parse, code-transaction-validate, code-atomic-reassign-delete, code-base-repository-atomic, code-js-validation-mirror |
| **M3** budgets, remaining, alerts (SC3, SC4, SC6) | budget-live-allocation, budget-limits-exceed-total-warning, budget-remaining, budget-desktop-dark, live-budget-impact-warning, toast-75pct-alert, live-over-budget-warning, server-confirm-over-budget, critical-banner-every-page, alert-centre | code-alert-engine-check, code-alert-insert-if-new, code-budget-calculator |
| **M4** dashboard, charts (SC5, SC10) | dashboard-mobile, dashboard-desktop, dashboard-desktop-dark, charts-mobile, charts-desktop | code-spending-analysis, code-sql-daily-totals |
| **M5** forecast, suggestions, goal, recurring (SC7, SC11, SC12, E2, E8) | forecast-and-suggestions-mobile, forecast-desktop, goal-progress-mobile, goal-step4-onboarding, recurring-payments | code-forecast-template-method, code-forecast-two-methods, code-forecast-backtest, code-greedy-allocation, code-largest-remainder, code-goal-progress, code-recurring-catch-up |
| **M6** history, search (SC8, SC9) | history-comparison-mobile, history-desktop, instant-search-mobile | code-merge-sort, code-search-filters, code-sql-correlated-subquery, code-history-pivot |
| **M7** extras (E3–E7, E9) | undo-toast, export-backup, printable-report, offline-add-form, offline-saved-on-device, offline-synced-toast | code-undo-stack, code-undo-route, code-backup-validation, code-atomic-restore, code-offline-sync-api, code-indexeddb, code-sync-js |
| **M8** testing, appendix | test-coverage-94pct, code-appendix-cover | terminal-pytest-summary, terminal-pytest-services, terminal-coverage, terminal-wcag-contrast, code-test-merge-sort, code-test-alert-engine, code-test-suggestions |

**Important:** screenshots of data your brother entered himself are stronger evidence for Criterion E than demo data. Take some on his phone after he has used it for a week.
