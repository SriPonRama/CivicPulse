# CivicPulse – Client Clarification Questions

**Client:** Tarang Broadband Private Limited

**Client Contact:** Anoop Menon

**Role:** Head of Customer Experience

**Project:** CivicPulse – Phase 1: Data Foundation and Service Analytics

**Status:** Draft – Awaiting submission to client

## Purpose

After reviewing the Business Requirements Document,
the following clarification questions have been prepared
to resolve ambiguous business rules before finalising
the technical design and analytical measures.

## Question 1 – Resolution Time Calculation

Should the resolution clock stop when a ticket reaches
RESOLVED, or only when it reaches CLOSED?

Since tickets may be automatically closed after
48 hours of customer silence, we would like to confirm
which timestamp should be used for resolution reporting.

## Question 2 – Issue Grouping for Repeat Complaints

Could you provide or confirm the approved mapping of
individual issue types into common fault groups?

For example, should issue types such as NO INTERNET
and LINK DOWN be treated as the same underlying fault
when identifying repeat complaints?

## Question 3 – Customer Waiting Time

Does the source system maintain historical timestamps
for when a ticket enters and exits AWAITING CUSTOMER?

If this information is not available in the monthly
exports, is there another authorized source from which
we can obtain the waiting-time history?

We want to avoid estimating or inventing customer
waiting durations.

## Question 4 – First-Time Resolution Reporting

Should monthly first-time resolution figures remain
provisional until the complete seven-day repeat window
has elapsed?

For example, should a ticket be considered successfully
resolved only after it has passed the repeat observation
window without another qualifying complaint?

## Question 5 – Area-Wide Outages

When multiple customers report the same area-wide
network outage, should those complaints count as repeat
complaints against the respective area teams?

Alternatively, is there an outage or incident reference
that should be used to distinguish a shared network
incident from an individual customer fault?

## Question 6 – October 2026 Export

The October 2026 export appears to differ from the other
monthly files.

Could you clarify what changed in the export format
or ticket system?

Is there a revised data dictionary or an updated
field mapping that we should follow?

## Question 7 – SLA Mapping

Could you confirm whether the supplied targets file
contains the complete issue-type and plan-wise
resolution SLA mapping?

If there are additional SLA exceptions or rules,
please share the relevant documentation.

## Closing

These clarifications will help us establish consistent
business definitions, build a reliable analytical
foundation and ensure that the dashboard reflects
Tarang Broadband's actual operational requirements.

Thank you.
