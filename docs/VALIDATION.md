# What the alpha has demonstrated

## Local replay

On 16 December 2026, the Lab replayed ten synthetic scenarios twice through a loopback HTTP server. Each run had 28 observations, including ten baselines. The [benchmark](../experiments/temporal_benchmark.py) matched five expected price changes and produced no extra events on the other 13 transitions. All five events linked to baseline and supporting evidence. Both runs agreed on the candidates, statuses and scores.

Reproduce from the installed source tree with `python -m experiments.temporal_benchmark`. Price changes during a promotion and a reversion count in both directions. A changed PDF date and a new URL are negative controls for price alerts. This experiment does not evaluate PDF parsing, entity resolution across URLs, remote rendering or performance on unseen sites.

## Live collection pilot

On 16 December 2026 the prototype used Python 3.12 and context.dev 2.60.0 for three authenticated requests on Quotes to Scrape. The broad filter and the page-one filter each matched ten text-author pairs. Both reported more pages. A filter for page 999999 matched no responses even though ten quotes were present in the HTML. The service reported two credits each, six overall. These historical costs are not pricing guarantees. The experiment exercised Observer. Dual-source Monitor checks have been tested with simulated SDK traffic.

## Rebuild the guide images

Install the test extra and Google Chrome. Run `python -m experiments.replay_prices` followed by `python -m experiments.screenshots`. Chrome captures the two sections of the generated file and checks horizontal overflow at 360 pixels. The images use synthetic observations only.
