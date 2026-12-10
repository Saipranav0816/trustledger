# 12 — Literature survey: what already exists, and what TrustLedger does differently

> For the report's Literature Survey chapter, the PPT and judges' questions. Papers 1–5 are the references from the screening deck. The other systems were checked on the web on 10 Dec 2026 (sources at the end).

## 1. What already exists

| # | Existing work | What it does | What it leaves open |
| --- | --- | --- | --- |
| A | **Crowdfunding portals** (Milaap, Ketto, ImpactGuru) | People raise money for one person or cause. Milaap says it releases money only after it reviews documents, bills or invoices, and donors see payouts and the organiser's updates. | The proof is the bill the organiser uploads and the updates they choose to post. There is no independent check that the item reached the person, and no public, tamper-evident record. |
| B | **Donation aggregators** (Give / GiveIndia) | Donors give to vetted NGOs. Give collects impact reports **every 6 months**, makes field visits after ₹20 lakh is raised, and publishes annual reports with stories and photos. | Reporting is **periodic and pooled** (per programme, not per rupee). A donor can't see which family their own ₹500 reached, or when. |
| C | **Government registry** (NGO Darpan, NITI Aayog) | Gives each NGO a unique ID so it can apply for government schemes and grants, and so the public can search registered NGOs. | It tells you an NGO *exists*, not how it *spends*. There is no donation-level or delivery-level tracking. |
| D | **Accounting / ERP** (Tally, QuickBooks) | The NGO's internal books. | Internal only, so the public and donors can't see it. Entries can be edited by whoever runs the books. |
| E | **Blockchain donation tracking** (BitGive GiveTrack; papers 1, 2 and 5) | Donations are recorded on a blockchain (Bitcoin, or Ethereum smart contracts), so the money's path from wallet to wallet is public and can't be rewritten. | It needs crypto or gas fees and technical skill, and crypto prices swing. Most importantly, **the chain only sees money moving between wallets**. It cannot prove that the rice reached the family in the village (the "off-chain delivery" problem). |
| F | **Pay-on-outcome** (Alice) | Donations are frozen until a named validator confirms the charity met its goal; otherwise the donor is refunded. | Closest in spirit to us, but at the level of the goal, through outside validators and on blockchain. It has no field proof by GPS photo or beneficiary code, and no fraud rules. |
| G | **NGO management systems** (paper 3, Auti et al. 2023) | Manage operations, donor engagement and reporting for an NGO. | Better admin and engagement, but transparency is still by report. Money is not locked to a case, and there is no proof gate before closing. |
| H | **AI/ML donation matching** (paper 4, Hiwrale 2025) | Matches donated food and clothes to people who need them. | Solves *matching*, not *accountability*. Nothing proves the delivery or stops misuse. |

## 2. The gap, in one line

Existing systems either **show money moving** (crowdfunding, blockchain) or **report afterwards** (aggregators, ERP, NGO software). None of them **locks the money to one family's need and refuses to close it until the delivery is proven**, in a way that a normal donor can check for free.

## 3. What TrustLedger does differently

| TrustLedger feature | Who already does something close | What is new in TrustLedger |
| --- | --- | --- |
| **Earmarked, capped money:** each rupee is locked to one approved need, and over-funding is refused | Crowdfunding (per campaign), Alice (frozen until goal) | Enforced by the server for every need, with caps. The NGO itself can't move it, and leftover money visibly goes to the General Fund. |
| **Proof before closure:** shop bill + GPS photo + a code that the family itself confirms | Milaap reviews bills; Give does field visits | The **beneficiary** confirms through their own phone, not the volunteer. Families without phones have a witness or paper fallback. The system **blocks** closing until the proof passes. |
| **Automatic fraud checks:** photo too far away, too old or reused; duplicate beneficiary; inflated price | Mostly manual checks today | Rule-based red flags run on every upload (GPS distance, EXIF date, perceptual hash, fair-price table), plus a random 1-in-10 spot check. |
| **Tamper-evident public ledger:** hash chain + nightly Merkle root on GitHub | Blockchain projects (papers 1, 2, 5; GiveTrack) | The same "you can't secretly rewrite history" property, with **no crypto, no fees and no wallet**. Anyone can press Verify, and a database edit shows red at the exact entry. |
| **Follow-my-rupee for each donation:** QR receipt → trail and map, donor → NGO → shop → village | Aggregators give periodic programme reports | Per contribution and in real time, with proof at each stop. |
| **Privacy by design** (DPDP Act 2023) | Public blockchains expose wallet trails; crowdfunding shows beneficiaries openly | Names and phones are masked on public pages, GPS is rounded, and photo metadata is stripped. |
| **NGO Trust Score**, computed from the NGO's own record | NGO Darpan (registration only), outside rating sites | Computed live from proof on time, speed, open flags and answered public questions. It helps donors choose and tells NGOs what to improve. |
| **Built for the field:** voice entry (Kannada/Hindi/English), phone-first, one "Today" inbox | ERP / NGO software is office-first | Low effort for coordinators and admins, so a small NGO can actually use it. |
| **Zero cost, open stack** (FastAPI, MongoDB, free hosting) | Blockchain needs gas fees; ERP needs licences | Any grassroots NGO can run it for ₹0. |

## 4. Paragraph you can paste into the report

> Existing donation systems address transparency in one of two ways. Crowdfunding portals and blockchain-based platforms make the **movement of money** visible: GiveTrack and the Ethereum-based frameworks surveyed [1], [2], [5] record transfers on an immutable chain, but they cannot prove that goods reached the beneficiary, which is the off-chain delivery problem. They also add cryptocurrency costs and complexity. Aggregators such as Give, and NGO management systems [3], rely on **periodic reports** that pool funds by programme, so a donor cannot trace a single contribution. Government registries such as NGO Darpan verify an NGO's identity but not its spending, and matching systems [4] optimise allocation but not accountability. TrustLedger closes this gap by **earmarking each contribution to an approved case and enforcing proof-before-closure**: a vendor invoice, a geo-tagged photo validated by rule-based fraud checks, and a one-time code confirmed by the beneficiary. Every step is recorded in a SHA-256 hash-chained ledger whose daily Merkle root is published publicly. This gives blockchain-grade tamper evidence on a free, open-source stack, while public pages follow DPDP data-minimisation principles.

## 5. Sources (checked 10 Dec 2026)
- Give, "Where your donation goes": https://give.do/where-your-donation-goes
- Milaap help, "How do I know if the money I donated reaches the beneficiary": https://milaap.zohodesk.in/portal/en/kb/articles/how-do-i-know-if-the-money-i-donated-reaches-the-beneficiary
- NGO Darpan (NITI Aayog): https://ngodarpan.gov.in
- RESET, "GiveTrack: Tracking your charity donations on the blockchain": https://en.reset.org/givetrack-tracking-your-donations-blockchain-10012017/
- UK Fundraising, "Blockchain startup offers transparency tool to track donations to charity" (Alice): https://fundraising.co.uk/2017/05/04/blockchain-startup-offers-transparency-tool-to-track-donations-to-charity/
- Papers 1–5: the screening-deck references (listed in the report's reference list).
