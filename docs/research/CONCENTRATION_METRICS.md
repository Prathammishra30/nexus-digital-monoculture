# Concentration Metrics

## Purpose and boundary

NEXUS reports **register-based dependency concentration**, not market share,
transaction share, outage probability, or a composite risk score. Missing
traffic allocation data is material: a declared service dependency does not
establish equal transaction volume.

## Direct primary-vendor HHI

For one service category, the allocation population is the set of unique
service instances with an explicit direct primary vendor dependency. Let `n` be
the included instance count and `n_i` the count directly allocated to vendor
`i`. The register-based share and standard HHI are:

```text
p_i = n_i / n
HHI = sum((100 * p_i)^2)
```

Shares sum to one across this stated population. HHI is between 0 and 10,000:
a single included vendor is 10,000 and two equally represented vendors are
5,000. Each output names its allocation unit, denominator, and excluded count.

Required direct dependencies are primary allocation candidates. An `ANY_OF`
backup is not treated as an equal primary allocation without actual allocation
evidence; it is evaluated in counterfactual availability instead. Records
without a valid direct primary allocation are excluded and reported. An empty
or unsupported population returns insufficient data, not zero concentration.

## Additional exact metrics

- **Critical direct dependency fraction:** unique critical service instances
  directly depending on a named vendor divided by all unique critical service
  instances in the same snapshot and threshold.
- **SPOF finding:** a provider whose exact simulated failure makes critical
  services unavailable for at least a configured count of unique institutions.
- **Upstream exposure:** exact simulation of a shared upstream failure. It is
  separate from HHI because overlapping upstream paths are not a normalised
  allocation population.
- **Institution exposure:** a count of unique unavailable services in one
  stated scenario; it is not an outage likelihood or loss estimate.

## Worked synthetic calculation

If 10 declared primary service instances allocate 7 to `Vendor A` and 3 to
`Vendor B`, then `p_A = 0.7`, `p_B = 0.3`, and:

```text
HHI = 70^2 + 30^2 = 5,800
```

This means the register allocation is concentrated. It does not prove that
Vendor A handles 70 percent of live transactions, that either vendor will
fail, or that contingency is absent.

## Interpretation and validation

HHI is a standard concentration formula, but its interpretation follows the
denominator. NEXUS does not apply thresholds as a banking-compliance conclusion
or combine overlapping upstream exposure into ordinary HHI. Implementation
tests cover normalisation, empty populations, duplicate records, bounds, and
direct-versus-upstream separation. Observed fixture results and benchmarks are
recorded after verification, not asserted here in advance.
