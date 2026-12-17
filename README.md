# Cost Estimate Calculator

Compare ways to run a service over one month without opening a cloud account.
Give both plans the same fictional prices, estimate each plan's usage, and see
which plans exceed a budget. There are no dependencies beyond Python 3.10+.

## Run the example

```sh
python estimate.py month.example.json
python -m unittest discover -v
```

The sample compares 720 instance-hours (one machine for a 30-day month) with
350 instance-hours. Each plan uses the same 30 GB-months of storage and serves
42,500 requests. At the fictional rates in the file, the first plan comes to
35.33 USD and the second to 17.57 USD, a difference of 17.76 USD. The budget is
30.00 USD, so only the first plan is marked over budget.

## Input and accounting rules

- Put quantities and rates in JSON strings (for example, `"0.048"`), not JSON
  numbers. All values are nonnegative, with up to 12 digits before and after
  the decimal point. Request counts are whole numbers; fractions of an instance
  hour or GB-month are allowed. Use distinct scenario names (case insensitive).
- Instance hours are the sum of all instances' active time. Estimate GB-months
  as the average stored GB over the comparison month. Enter requests as a count;
  the tool divides by 1,000 and prorates, without rounding up to request blocks.
- The report gives unrounded component costs and rounds each scenario's total
  once, half up, to two decimal places. It compares those rounded totals.
  The first scenario is the baseline; a negative delta means a lower estimate.
  A total equal to the budget is not over budget. Set the budget to JSON
  `null` to skip the budget check.
- The currency is a display label, not an exchange-rate lookup; use the same
  two-decimal currency convention across all inputs. One rate card applies to
  all scenarios. A successful estimate exits 0 even if above budget; invalid
  input exits 2. Output is JSON, so it can also be saved to a file.

## Try it

Change the Scheduled plan's request count to 3,200,000. Predict which plan now
costs more before running it. With the sample rates the Scheduled total becomes
30.20 USD: it is still 5.13 USD cheaper than Always on, but now also misses the
30.00 USD budget. To find out why, compare the two unrounded request charges.

This is an offline planning estimate, not a live vendor price, quote or billing
statement. It does not account for free tiers, discounts, taxes, minimums,
network egress, variable tariffs or currency conversion.
