# NEXUS | Three-minute screening demo

Before recording, open the guest demo once and wait for the graph. Return to the landing page. Record in a clean window with no inbox, credentials or provider dashboards visible. Use the six-step public Demo Mode. Pause for each result.

### 0:00–0:25 · Landing page

Which single vendor could switch off your bank? Imagine a customer trying to make a payment. Their bank looks healthy, but a technology provider upstream has gone down. Now imagine several banks depend on that same provider. We built NEXUS to show where that can happen, which services would be affected and what a backup would actually change.

### 0:25–0:55 · Choose Try the bank demo, then Demo Mode

Here we have a synthetic register of 25 fictional co-operative banks. Each bank lists its services, the vendors it relies on and the importance of each service. NEXUS connects those records into a dependency map. A bank can see its own supplier list. The advantage of this shared view is that we can also see when a decision that looks reasonable at one bank creates a concentration across many banks.

### 0:55–1:20 · Next, Synapse

Follow this payment service to Shared TSP C. TSP stands for technology service provider. The lines lead back to different banks, but the same provider sits behind them. That gives us a specific question we can test. If this one provider becomes unavailable, which critical services lose the dependency they need?

### 1:20–1:55 · Next, Kill Switch, then Next for results

I’ll simulate that failure. Everything you see happens inside the model. We never take a real payment system offline. In this register, 12 banks lose a service. That is 12 service disruptions, all classified as critical. The distinction matters because one bank could lose multiple services. We count banks separately. We can also follow the affected paths back to the register and see why each service appears in the result.

### 1:55–2:25 · Next, Mitigation

Would a second provider solve the problem? Here we use a separate, smaller example so the comparison is easy to inspect. Two vendors can have different names and still depend on the same region. If that region fails, both routes can go down together. NEXUS compares that case with a ready, independent backup. This lets a team check a proposed change before committing to it.

### 2:25–3:00 · Next, Reports, show Export HTML

The last step is a report that a technology team can take to a risk review. It ties the scenario to the affected services and the evidence behind them. The result depends on what was recorded. A missing supplier relationship still needs investigation. We are showing the consequences of a specified failure, not predicting when it will happen. Our next step is to validate those dependency records with banks and test recovery assumptions with their vendors. That is NEXUS by Team Nexus. Find the weak point before it breaks everything.
