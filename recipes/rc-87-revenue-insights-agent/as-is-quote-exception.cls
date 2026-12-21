/*
 * OPTIONAL — only needed if the org has an after-insert Quote trigger that force-enables revenue
 * recommendations on every renewal quote (in the reference org: trigger SM_QuoteRenewalRecommendations,
 * which enqueues SM_RenewalRecommendationQueueable). Without this exception, the as-is quote gets
 * recommendations applied ~1-3 minutes after creation and becomes identical to the AI quote.
 *
 * Detect it with:
 *   SELECT Name, Status FROM ApexTrigger WHERE TableEnumOrId = 'Quote'
 *
 * Patch: in the queueable's execute(), add Name to the Quote query and return early for as-is quotes.
 * The wrapper flow RI_Create_AsIs_And_AI_Renewal_Quotes names that quote "Renewal Quote - As-Is"
 * in the same transaction, before the job's first run.
 */

// BEFORE
List<Quote> qs = [SELECT Id, CalculationStatus, IsRevenueRecommendationEnabled FROM Quote WHERE Id = :quoteId];
if (qs.isEmpty()) { return; }
Quote q = qs[0];

// AFTER
List<Quote> qs = [SELECT Id, Name, CalculationStatus, IsRevenueRecommendationEnabled FROM Quote WHERE Id = :quoteId];
if (qs.isEmpty()) { return; }
Quote q = qs[0];
// As-is renewal quotes (named by RI_Create_AsIs_And_AI_Renewal_Quotes) are deliberately left without recommendations
if (q.Name != null && q.Name.containsIgnoreCase('As-Is')) { return; }
