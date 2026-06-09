# 🚀 KLAR CRM: Autonomous AI Proposal Agent
### Internal Documentation for Sales & Engineering Teams

---

## 1. Executive Summary
The **Klar Autonomous AI Agent** is a state-of-the-art "Invisible Sales Assistant" designed to eliminate manual research and back-and-forth negotiation for our Relationship Managers (RMs). It automates the entire journey from lead requirement capture to client approval using live GDS data (TripJack/RateGain) and iterative AI reasoning (Groq).

---

## 2. Core Vision: The "Invisible Sales Agent"
Traditionally, an RM spends hours searching for flights and hotels, building PDFs, and revising them when a client asks for changes. 

**With the AI Agent:**
1.  **RM** triggers the agent for a Lead.
2.  **AI** searches live markets, applies markups, and builds a 3-tier itinerary.
3.  **AI** chats directly with the client on a private web link to handle revisions.
4.  **RM** is notified only when the client clicks "Approve."

---

## 3. The 3-Tier "Good-Better-Best" Strategy
To maximize conversion, the AI always generates three distinct package options for every lead:
*   **Budget Option**: Focuses on the absolute lowest price (Economy flights + 3-star hotels).
*   **Best Value (Recommended)**: Focuses on the best ROI (Direct flights + 4-star central hotels).
*   **Premium Option**: Focuses on luxury (Business class + 5-star resorts).

---

## 4. Key Features
### ⚡ Autonomous GDS Integration
The agent connects directly to **TripJack** (Flights) and **RateGain** (Hotels) to fetch real-time inventory and pricing. No more stale data.

### 📱 Interactive Client Webpage
Every proposal is delivered as a secure, mobile-friendly web link.
*   **Live Itinerary**: Day-to-day timeline of the trip.
*   **Revision Chatbox**: A dedicated chat where the client can say *"Make the hotel cheaper"* and the AI instantly updates the page.
*   **One-Click Approval**: A final "Approve" button that notifies the RM instantly.

### 💰 Smart Markup Engine
Integrates with our internal Markup API to bake in agency commissions (e.g., +10% or fixed service fees) before the final proposal is presented.

### 📲 WhatsApp Automation
Automated delivery of the proposal link directly to the client's phone number from the CRM backend.

---

## 5. Technical Architecture
| Component | Technology | Role |
| :--- | :--- | :--- |
| **Brain** | Groq (Llama 3.3 70B) | Handles reasoning, tool calling, and client chat. |
| **Backend** | Python (FastAPI) | Orchestrates API calls and database updates. |
| **Database** | Supabase (PostgreSQL) | Stores leads, requirements, and active proposals. |
| **Real-time** | Supabase Real-time | Updates the client's screen instantly during the chat loop. |
| **Frontend** | React | Powers the RM Command Center and the Client Proposal Page. |

---

## 6. Standard Operating Procedure (SOP)
### For Relationship Managers (RMs)
1.  **Requirement Entry**: Ensure the `Lead Requirements` form (Destination, Dates, Pax) is filled in the CRM.
2.  **Command Center**: Open the **AI Command Hub** and enter: `/generate [Lead_ID]`.
3.  **Monitor**: Watch the live status as the AI fetches data and sends the WhatsApp message.
4.  **Closing**: Once notified that the client has "Approved," review the final marked-up price and issue the invoice.

---

## 7. Future Roadmap
*   **Phase 1**: API Connectivity and 3-Tier Logic.
*   **Phase 2**: RM Command Center & Client Webpage.
*   **Phase 3**: Multi-language AI Support (Hindi/English).
*   **Phase 4**: Automated Payment Gateway integration for Zero-Human booking.

---
*Developed for Klar World by the Advanced AI Agentic Team.*
