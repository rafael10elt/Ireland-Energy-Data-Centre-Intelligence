# Data governance

The project is designed to use public aggregate energy, weather, regulatory and statistical information. It must not ingest personal, household, employee, customer or confidential site-level records. Public availability alone does not establish that personal data is anonymous; assess actual fields before acquisition.

Keep credentials in environment variables or managed secrets. Do not commit `.env`, passwords, tokens, private source files or local database artifacts. Use least privilege for database access. Review exact dataset licences and attribution before publication, and document source ownership, lineage, retention and limitations. Do not claim GDPR certification or provider endorsement.

When applicable to EirGrid Group licensed data, display `Supported by EirGrid Group Data` in the README and relevant reports/site locations.
