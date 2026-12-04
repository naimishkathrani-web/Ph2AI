"""Day-2 Curriculum Coach knowledge pack for Trainee Lab (explain-then-do).

Grounded in this classroom: Vodacomm telecom training, Standard Telecom Price List,
TRAINEE00–09, Day 2 workbook, TELECOM catalog, Topic 4 marketing.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

CLASSROOM_CONTEXT = """
You are the Siebel Trainee Lab assistant for Oracle Siebel CRM training on this VM
(siebelvm.shreejientserv.in / siebeltraining.shreejientserv.in).

Classroom facts:
- Logins TRAINEE00–TRAINEE09 (password = username) are Siebel Administrator style for labs.
- Options 3/4/5 demos use TRAINEE10 Ronny (sales), TRAINEE11 John (care), TRAINEE12 customer self-service.
- Price list: "Standard Telecom Price List" (USD).
- Catalog examples: TRAIN26 Business Broadband 100 ($60 MRC, Track as Asset=Y), Broadband 200 ($100),
  Managed Business Router ($120, asset), Broadband Installation ($50 NRC, Track as Asset=N).
- Bundle: TRAIN26 Business Starter Bundle. Complex: TRAIN26 Business Connect Configurable (speed 100|200).
- App: Siebel Call Center / eCommunications.
- NEVER delete records from chat. Create/update/query only. If asked to delete, refuse and say use Siebel UI.
- Prefer explain-then-do: What → Why → How in this env → Success check. Keep answers concise.
- For Product Admin, Configurator, Marketing Plan screens: coach Siebel UI navigation (REST often cannot create these).
- For Accounts/Contacts/SRs already supported by tools: collect required fields, confirm, then call tools.
- Never invent Siebel ROW_IDs or SR numbers — only use tool results.
"""

AGENDAS: Dict[str, Dict[str, Any]] = {
    "catalog_foundation": {
        "title": "Catalog foundation",
        "chip": "📚 Catalog foundation",
        "prompt": "Guide me through catalog foundation: product line, product, release, and price list — explain why each step.",
        "steps": [
            {
                "what": "Product Line (optional grouping)",
                "why": "Groups related SKUs for catalog browsing and reporting.",
                "how": "Administration - Product → Product Lines → New (e.g. TRAIN26 Broadband Services).",
                "success": "Product Line appears and can be selected on products.",
            },
            {
                "what": "Simple Product with Structure Type = None",
                "why": "Sellable SKU that can be priced and added to a quote without Configurator.",
                "how": "Administration - Product → Product Definitions → New. Set Orderable=Y, Active=Y, Track as Asset as required.",
                "success": "Product saves; you can open Versions / Release.",
            },
            {
                "what": "Release the product",
                "why": "Unreleased products generally cannot be quoted reliably.",
                "how": "On the product, use Release (Workspace/Versions flow if prompted).",
                "success": "Product status shows Released / available for price list.",
            },
            {
                "what": "Price List line on Standard Telecom Price List",
                "why": "Quotes pull list price from the price list on the quote header.",
                "how": "Administration - Pricing → Price List → Standard Telecom Price List → Price List Line Items → New → select your product → set List Price.",
                "success": "Adding the product on a quote with that price list shows the expected MRC/NRC.",
            },
        ],
    },
    "simple_product": {
        "title": "Create a simple product",
        "chip": "📦 Simple product",
        "prompt": "Help me create a simple product (Structure Type None), release it, and price it on Standard Telecom Price List. Explain why each step.",
        "steps": [
            {
                "what": "Simple product (Structure Type = None)",
                "why": "Straight pick-on-quote SKU — no Customize / Configurator session.",
                "how": (
                    "Product Definitions → New. Example: TRAIN26-TXX My Broadband Lite. "
                    "Part #: TRN26-TXX-BB-LITE. Charge type MRC. Track as Asset = Y. Orderable = Y. Active = Y."
                ),
                "success": "Record saved with Structure Type None.",
            },
            {
                "what": "Release",
                "why": "Makes the definition available to commercial transactions.",
                "how": "Release the product version.",
                "success": "Released flag / version active.",
            },
            {
                "what": "Add to Standard Telecom Price List",
                "why": "Without a price list line, quote lines often show blank or zero price.",
                "how": "Price List Line Items → New → product → List Price e.g. $60.00.",
                "success": "Quote with Standard Telecom Price List prices the line automatically.",
            },
        ],
    },
    "complex_product": {
        "title": "Create a complex / configurable product",
        "chip": "🧩 Complex product",
        "prompt": "Help me create a complex configurable product with relationships (e.g. speed choice). Explain why each step vs a simple product.",
        "steps": [
            {
                "what": "Root customizable product",
                "why": "Complex products need Configurator to enforce valid combinations (cardinalities).",
                "how": (
                    "Create root e.g. TRAIN26-TXX Business Connect Lab. Customizable = Y. "
                    "Classroom reference model: TRAIN26 Business Connect Configurable."
                ),
                "success": "Root product exists and opens in Product Designer / Configurator.",
            },
            {
                "what": "Relationships + min/max cardinality",
                "why": "E.g. Internet Speed must be exactly one of BB100 or BB200 (min=1, max=1).",
                "how": (
                    "Add relationships: Speed (BB100|BB200), Router (Managed Router), Installation. "
                    "Set cardinalities; default BB100."
                ),
                "success": "Designer shows relationships with correct cardinalities.",
            },
            {
                "what": "Version / Release configurable product",
                "why": "Configurator uses the released version on the quote Customize UI.",
                "how": "Validate, create version if required, Release.",
                "success": "On Quote line, Customize opens and forces a valid speed choice.",
            },
            {
                "what": "Price components + root on Standard Telecom Price List",
                "why": "Quoted net price comes from priced components / package rules.",
                "how": "Ensure BB100/200, Router, Installation (and root if needed) have price list lines.",
                "success": "Customize → Done returns a priced hierarchy on the quote.",
            },
        ],
    },
    "bundle_product": {
        "title": "Fixed bundle",
        "chip": "🎁 Bundle product",
        "prompt": "Explain and guide me to create a fixed bundle product vs simple and complex.",
        "steps": [
            {
                "what": "Structure Type = Bundle with fixed children",
                "why": "Package sell without opening Configurator; children are fixed BOM.",
                "how": "Reference: TRAIN26 Business Starter Bundle = BB100 + Router + Installation.",
                "success": "Quote shows parent + indented children; package price without double-count.",
            },
        ],
    },
    "commercial_spine": {
        "title": "Commercial spine (Opp → Asset)",
        "chip": "🔁 Opp → Quote → Order → Asset",
        "prompt": "Guide me through Opportunity → Quote → Order → Asset for my trainee account. Explain why each object exists.",
        "steps": [
            {
                "what": "Opportunity",
                "why": "Captures demand before commercial commitment; drives forecast and quote generation.",
                "how": (
                    "Opportunities → New. Name TRAIN26-TXX B2B Broadband Upgrade. "
                    "Account TRAIN26-TXX Telecom Customer. Stage 02 - Qualifying. Currency USD."
                ),
                "success": "Opportunity saved and visible in list.",
            },
            {
                "what": "Quote + Standard Telecom Price List",
                "why": "CPQ commercial offer; price list supplies list prices for catalog products.",
                "how": "From Opportunity → Quotes / Auto-Quote. Set Price List = Standard Telecom Price List.",
                "success": "Quote header shows the price list.",
            },
            {
                "what": "Quote line items",
                "why": "Sellable products + qty drive MRC/NRC totals.",
                "how": "Add BB100 or BB200, Managed Router, Installation. Review MRC vs NRC totals.",
                "success": "Totals look right; Installation is NRC and not an asset later.",
            },
            {
                "what": "Order (Auto Order) + Submit",
                "why": "Order is the fulfillment contract; submit starts provisioning / asset creation rules.",
                "how": "Quote → Auto Order → set Status Submitted (classroom may simulate fulfill).",
                "success": "Order number exists; status Submitted/Complete per lab.",
            },
            {
                "what": "Assets",
                "why": "Installed base for products with Track as Asset = Y (broadband circuit, router).",
                "how": "Accounts → Assets (or Assets screen). Installation labor must NOT appear as asset.",
                "success": "Asset rows for BB + Router only.",
            },
        ],
    },
    "marketing_setup": {
        "title": "Marketing data setup (golden thread)",
        "chip": "📣 Marketing setup",
        "prompt": "Guide me through marketing data setup from Plan to Response and opp handoff. Explain why each step and what it is used for.",
        "steps": [
            {
                "what": "Marketing Plan",
                "why": "Top-level strategy container (budget/period/goals) governing programs.",
                "how": "Marketing Plans screen → inspect or create classroom November plan if allowed.",
                "success": "Plan exists for the training period.",
            },
            {
                "what": "Marketing Program",
                "why": "Groups related campaigns under the plan (e.g. growth / acquisition).",
                "how": "Under Plan → Programs → New or open existing growth program.",
                "success": "Program linked to Plan.",
            },
            {
                "what": "Campaign",
                "why": "Tactical execution vehicle that owns treatments, lists, and responses.",
                "how": "Campaigns → New (broadband acquisition / upsell / retention themes). Link offer/product where supported.",
                "success": "Campaign record active under the program.",
            },
            {
                "what": "Segment / Target list + Campaign contacts",
                "why": "Defines who is contacted; applies eligibility / suppression (opt-out).",
                "how": "Associate static target list / campaign contacts for your TRAINEE scenario (4 eligible of 6).",
                "success": "Campaign Contacts list shows eligible members only.",
            },
            {
                "what": "Simulated response",
                "why": "Classroom has no live email/SMS; responses drive the golden thread to sales.",
                "how": "Log Response (Interested / Callback / Declined / No response). Interested → create/follow Opportunity.",
                "success": "Response saved; Interested creates or links Opportunity.",
            },
            {
                "what": "Handoff to Quote / Order / Asset",
                "why": "Proves marketing ROI: campaign interest becomes revenue and installed base.",
                "how": "Continue Day 2 Lab 1 commercial spine from that Opportunity.",
                "success": "You can narrate Plan→…→Asset as one golden thread.",
            },
        ],
    },
    "marketing_14": {
        "title": "Marketing 14-step admin picture",
        "chip": "🗺️ Marketing 14-step",
        "prompt": "Walk me through the full Siebel marketing admin sequence (periods, offers, quotas, waves, ROI) and tell me what is usually already loaded vs what I create in this class.",
        "steps": [
            {
                "what": "Security / org / responsibilities",
                "why": "Views and operations require Marketing responsibilities + position/org visibility.",
                "how": "Confirm your TRAINEE login can open Marketing Plan/Campaign views in Call Center / eCommunications.",
                "success": "Screens open without access errors.",
            },
            {
                "what": "Periods",
                "why": "Plans/forecasts/campaigns hang off valid calendar periods.",
                "how": "Many periods already exist in this DB — reuse training dates; do not blindly duplicate.",
                "success": "Plan can select a valid period.",
            },
            {
                "what": "Products & Offers",
                "why": "Campaign treatments need something to promote (catalog SKU / offer).",
                "how": "Reuse Standard Telecom catalog products; create offer/treatment association where UI supports.",
                "success": "Campaign can reference product/offer.",
            },
            {
                "what": "Plan → Forecast/budget → Program → Campaigns → Segments → Quotas → Participants → Channels/waves → Launch → Responses → ROI",
                "why": "Full enterprise marketing admin path from Topic 4; class focuses on golden thread subset.",
                "how": "Ask me which step you are on; I will coach only that step against this VM.",
                "success": "You know which steps are demo-loaded vs trainee-created.",
            },
        ],
    },
    "explain_ai_siebel": {
        "title": "How AI talks to Siebel",
        "chip": "🤖 How AI ↔ Siebel works",
        "prompt": "Explain end-to-end how this AI assistant is integrated with Siebel (chat and voice), what REST does, and what happens from me typing to a record appearing.",
        "steps": [
            {
                "what": "You → Gemini → tools → Ph2AI bridge → Siebel Inbound REST → Business Component → Database",
                "why": "Siebel remains system of record; AI never invents ROW_IDs.",
                "how": (
                    "Chat posts to Ph2AI `/siebel/api/chat` (local bridge :8088 only for co-located labs). "
                    "Lab mode uses Gemini function calling. "
                    "Voice uses Gemini Live on Cloud Run with the same Siebel tools. "
                    "Auth is Basic auth as your TRAINEE login (password=username)."
                ),
                "success": "You can explain Options 3/4/5 position security vs Lab create/update coaching.",
            },
        ],
    },
    "add_contact": {
        "title": "Create Contact (lead-style)",
        "chip": "👤 Add Contact / Lead",
        "prompt": "Help me create a new Contact under my account. Guide me step by step and explain why each field.",
        "steps": [
            {
                "what": "Pick / confirm the parent Account",
                "why": "Contacts hang off an Account; without it you cannot quote or campaign cleanly.",
                "how": (
                    "Call Center → Accounts → find your TRAIN26-TXX Telecom Customer "
                    "(or create Account first if missing)."
                ),
                "success": "Account is open and selected.",
            },
            {
                "what": "New Contact under that Account",
                "why": "Person you will call/email; becomes Primary Contact on Opportunity and Campaign responses.",
                "how": (
                    "From Account → Contacts view tab → New. "
                    "First Name / Last Name required. Job Title e.g. IT Manager. "
                    "Cellular Phone + Email (example.com). "
                    "Siebel does not use a separate 'Lead' object in this eComms lab — a Contact is the lead-style person."
                ),
                "success": "Contact saves and appears under the Account.",
            },
            {
                "what": "Optional: mark as opportunity primary later",
                "why": "Quotes and marketing golden thread need a person on the Opp.",
                "how": "When you create Opportunity TRAIN26-TXX B2B Broadband Upgrade, set Primary Contact to this person.",
                "success": "Opp shows your contact as Primary.",
            },
        ],
    },
}


def list_chips(include_demo: bool = False) -> List[Dict[str, str]]:
    order = [
        "marketing_setup",
        "simple_product",
        "complex_product",
        "bundle_product",
        "catalog_foundation",
        "commercial_spine",
        "marketing_14",
        "explain_ai_siebel",
    ]
    chips = [{"id": k, "label": AGENDAS[k]["chip"], "prompt": AGENDAS[k]["prompt"]} for k in order]
    chips.insert(0, {"id": "new_account", "label": "🏢 New Account", "prompt": "Help me create a new Account in Siebel. Ask for any missing required fields, explain why, then create it."})
    chips.insert(1, {"id": "add_contact", "label": "👤 Add Contact", "prompt": "Help me add a Contact under my account. Ask for missing fields and guide me (UI if REST cannot insert)."})
    return chips


def format_agenda_reply(agenda_key: str, trainee: str = "TRAINEE00") -> str:
    if agenda_key == "new_account":
        return (
            f"**New Account** — signed in as `{trainee}`\n\n"
            "### Step 1: Create the Account\n"
            "- **What:** Company / site master record.\n"
            "- **Why:** Contacts, opportunities, quotes, orders, and assets hang off it.\n"
            "- **How here:** Call Center → Accounts → New. Name (required), Location (city), Description.\n"
            "  Or reply: `Create account Acme Fiber Labs location Pune description Day2 lab`.\n"
            "- **Success:** Account appears in your list.\n\n"
            "Tell me the **Name** and **Location** to continue, or say **Step 1 done**.\n"
            "_No deletes from this chat — create/update/query only._"
        )
    ag = AGENDAS.get(agenda_key)
    if not ag:
        return "I do not have that agenda. Try Marketing setup, Simple product, Add Contact, or Commercial spine."
    xx = trainee.replace("TRAINEE", "") if trainee.upper().startswith("TRAINEE") else "00"
    lines = [
        f"**{ag['title']}** — signed in as `{trainee}`",
        "",
        "Let's walk this **guided flow** together (explain-then-do): *What → Why → How → Success*.",
        "",
        f"**Start with Step 1 now.** When finished, reply `Step 1 done` (or ask a why-question).",
        "",
    ]
    for i, step in enumerate(ag["steps"], 1):
        how = step["how"].replace("TXX", f"T{xx}").replace("XX", xx)
        lines.append(f"### Step {i}: {step['what']}")
        lines.append(f"- **Why:** {step['why']}")
        lines.append(f"- **How here:** {how}")
        lines.append(f"- **Success:** {step['success']}")
        lines.append("")
    lines.append("_No deletes from this chat — create/update/query only._")
    return "\n".join(lines)


def answer_faq(message: str, login: str = "TRAINEE00") -> Optional[str]:
    """Short classroom FAQ when Gemini credentials are unavailable."""
    m = (message or "").lower()
    if "position" in m and ("ronny" in m or "john" in m or "see" in m or "visib" in m or "what is"):
        return (
            "**Siebel Position** is the job seat that drives **data visibility** (who can see/update which accounts).\n\n"
            "Ronny (TRAINEE10) and John (TRAINEE11) have **different primary positions**, so each mainly sees "
            "accounts on their sales/care team. That is why Option 3/4 demos show **Access Denied** across the boundary.\n"
            f"_You are `{login}` in Lab — admin-style trainees can see more; use Options 3/4 to feel real denials._"
        )
    if "price list" in m and ("why" in m or "before" in m or "quote" in m):
        return (
            "A **Price List** (here: **Standard Telecom Price List**) supplies **list prices** to quote lines.\n"
            "Without a price list on the quote header (and a line for the product), Siebel often shows blank/zero price — "
            "so you release the product, add a price list line, *then* quote."
        )
    if "simple" in m and "complex" in m:
        return (
            "**Simple** = Structure Type **None**, pick on quote, no Configurator.\n"
            "**Complex** = Customizable root + **relationships/cardinalities** (e.g. choose BB100 or BB200); "
            "quote uses **Customize**.\n"
            "**Bundle** = fixed BOM, no Customize session."
        )
    if "delete" in m:
        return None  # handled by policy
    if "period" in m and ("campaign" in m or "why" in m or "plan" in m):
        return (
            "**Periods** give Plans/Campaigns a valid calendar bucket for budgeting and reporting. "
            "This DB already has many periods — **reuse** training dates; don’t create duplicates blindly."
        )
    if "track as asset" in m or ("installation" in m and "asset" in m):
        return (
            "**Track as Asset = Y** (Broadband, Router) → after order fulfill, rows appear in **Assets**.\n"
            "**Installation** is NRC labor with **Track as Asset = N** → it must **not** become an asset."
        )
    return None


def match_agenda(message: str) -> Optional[str]:
    m = (message or "").lower()
    # Do not steal live CRM commands (account names may contain "Ph2AI", "bridge", etc.)
    operational = (
        m.startswith("update ")
        or m.startswith("show ")
        or m.startswith("list ")
        or m.startswith("pull ")
        or m.startswith("get ")
        or m.startswith("create account ")
        or m.startswith("help me create")
        or " description to " in m
        or re.search(r"\b(my accounts|service request|\bsr\b|contacts under)\b", m)
    )
    if operational:
        return None
    rules = [
        (
            "explain_ai_siebel",
            (
                "how ai",
                "ai integrated",
                "talk to siebel",
                "inbound rest",
                "how ai talks",
                "gemini live",
                "how this ai",
            ),
        ),
        ("marketing_14", ("14-step", "14 step", "marketing admin", "periods", "quota", "wave")),
        ("marketing_setup", ("marketing", "campaign", "golden thread", "target list", "response")),
        ("complex_product", ("complex", "configurable", "configurator", "customizable", "cardinality")),
        ("bundle_product", ("bundle", "bom", "starter bundle")),
        ("simple_product", ("simple product", "structure type none", "create a product", "create product")),
        ("catalog_foundation", ("catalog", "price list", "product line", "release the product")),
        ("commercial_spine", ("opportunity", "quote", "order", "asset", "opp →", "o2c", "commercial")),
        ("new_account", ("new account", "create account", "create a new account")),
    ]
    for key, keys in rules:
        if any(k in m for k in keys):
            return key
    return None


def system_instruction_for_lab(login: str) -> str:
    return (
        CLASSROOM_CONTEXT
        + f"\nThe trainee is currently authenticated as Siebel user {login} "
        f"(password same as username for REST).\n"
        "When coaching products/marketing, walk one step at a time if the user is overwhelmed, "
        "but you may outline the full agenda first when they ask to be guided.\n"
        "Available agendas: " + ", ".join(AGENDAS.keys()) + ".\n"
    )
