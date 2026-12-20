# Team Workspace message — measure definitions for approval

**To:** Rohit Sehrawat, General Manager, Operations  
**Subject:** CivicPulse Release 1.0 — confirmation of five service measure definitions

Hello Mr. Sehrawat,

As part of CivicPulse Release 1.0, we have documented the following five service measures for the dashboard and monthly site statements:

1. **Request volume:** Count of distinct request numbers raised in the selected reporting period, site and category. A request logged through multiple channels is counted once.
2. **Median time to complete (hours):** Median time from request raised to completion for completed requests with a valid duration.
3. **90th percentile time to complete (hours):** 90th percentile of the same valid completion durations, using linear interpolation.
4. **Open requests / backlog:** Count of distinct requests whose current status is not Completed, including Open, Assigned and On Hold.
5. **Share completed within contract time:** Completed requests meeting or beating the allowed time for their site and priority, divided by completed requests with valid duration and contract allowance.

For clock-hours contracts, duration is elapsed hours. For working-hours contracts, we will apply the working-hours calendar once its definition is confirmed. We will also use the approved category-to-priority mapping for contract allowances. Historical hold duration cannot be reconstructed from the current-status-only export, so we will report current On Hold requests separately unless suitable event history is supplied.

Could you please confirm these definitions in writing or send any corrections? We will save your reply in the project repository and treat it as the agreed measure specification.

Regards,  
CivicPulse Project Team
