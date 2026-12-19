# Same text, four strategies

Document: `support_playbook.txt` (plain prose, no headings), size=300. `|` marks where a chunk ends.

## fixed (11 chunks)

- `doc_a1dc72dd26-001` (300 chars): ...gate technical problems, and tier 3 is the engineering team. Agents should always check the product FAQ before asking a colleague. ⏎  ⏎ Customers may request a refund within 14 days of the initial purchase of an annual plan. Monthly plans are not refundable, but a cancellation takes effect at the end of...  |
- `doc_a1dc72dd26-002` (299 chars): ...cancellation takes effect at the end of the current billing month so the customer keeps access until then. Refunds above 2,000 USD must be approved by the support director. Approved refunds reach the customer's card within 7 business days, and the agent must tell the customer this timeline in the f...  |

## recursive (14 chunks)

- `doc_a1dc72dd26-003` (275 chars): ...product FAQ before asking a colleague. ⏎  ⏎ Customers may request a refund within 14 days of the initial purchase of an annual plan. Monthly plans are not refundable, but a cancellation takes effect at the end of the current billing month so the customer keeps access until then....  |
- `doc_a1dc72dd26-004` (280 chars): ...the customer keeps access until then. ⏎  ⏎ the customer keeps access until then. Refunds above 2,000 USD must be approved by the support director. Approved refunds reach the customer's card within 7 business days, and the agent must tell the customer this timeline in the first reply....  |

## heading (14 chunks)

- `doc_a1dc72dd26-003` (274 chars): ...product FAQ before asking a colleague. Customers may request a refund within 14 days of the initial purchase of an annual plan. Monthly plans are not refundable, but a cancellation takes effect at the end of the current billing month so the customer keeps access until then....  |
- `doc_a1dc72dd26-004` (241 chars): ...the customer keeps access until then. Refunds above 2,000 USD must be approved by the support director. Approved refunds reach the customer's card within 7 business days, and the agent must tell the customer this timeline in the first reply....  |

## semantic (12 chunks)

- `doc_a1dc72dd26-002` (235 chars): ...Customers may request a refund within 14 days of the initial purchase of an annual plan. Monthly plans are not refundable, but a cancellation takes effect at the end of the current billing month so the customer keeps access until then....  |
- `doc_a1dc72dd26-003` (203 chars): ...Refunds above 2,000 USD must be approved by the support director. Approved refunds reach the customer's card within 7 business days, and the agent must tell the customer this timeline in the first reply....  |

