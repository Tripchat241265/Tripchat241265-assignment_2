# specs/diagrams/

Mermaid diagrams that visualize the structured specification. Populated in
Phase 2, alongside `specs/url-shortener.yaml`.

Planned diagrams:

- `sequence.mmd` — sequence diagram for the URL-shortening flow (client →
  API → validation → persistence → response).
- `er-diagram.mmd` — entity-relationship diagram for the data model
  (URL record: code, original URL, timestamps, click count, referrer,
  expiry).
- `state-diagram.mmd` — state diagram for the URL lifecycle
  (active → expired → deleted).
