# Album anniversary calendar

Each entry in data/album-anniversaries.json contains an ISO date, artist, album, Wikidata item and supporting URL. The initial selection (15 December 2026) matched day-precision Wikidata P577 dates with dates in English Wikipedia album infoboxes. These are related sources, not independent proof of a worldwide premiere. The Who Sell Out and The Chronic link to additional corroboration from The Who and MusicBrainz. Numbers reflect one curated sample, not a complete discography.

For corrections, check the item, release territory and edition, and compare the precise date with the linked publication. Keep the QID stable for links and RSS deduplication. Never fill in missing dates. If removing a disputed album leaves a day empty, check a different album for that date. Exclude private collections. Source rows contain facts only.

Run python3 Scripts/album_calendar.py then python3 Scripts/test_album_calendar.py. Review rendered pages and the localized copy baseline when editing the catalog or templates. The daily job runs twice for resilience. Only the two landing pages and feeds normally change. Each RSS item is identified by its language, album and anniversary year. The separate Today Pick news pipeline is unchanged.

The alphabetical NME 26 October 2013 index in data/nme-2013.json uses the same fields, with a possibly partial or empty date and an English article link. A ten-character date must match the main table. Only the main table feeds anniversaries. For additions, check Wikidata against a linked Wikipedia infobox (English or French), MusicBrainz first release date or artist source. Revisit territory conflicts individually. Rankings and scans are excluded. Search merges the two tables by Wikidata ID.
