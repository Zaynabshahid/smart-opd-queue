// OPD screens (Member 3). Picked up automatically by main.jsx.
// icon names an icon in components/icons.jsx; cta marks the landing page buttons.
import "./opd.css";
import TokenDesk from "./TokenDesk.jsx";
import TriageDesk from "./TriageDesk.jsx";
import DoctorPanel from "./DoctorPanel.jsx";
import HallScreen from "./HallScreen.jsx";
import Bottleneck from "./Bottleneck.jsx";
import Followups from "./Followups.jsx";

export default {
  name: "opd",
  title: "OPD screens",
  order: 1,
  routes: [
    { path: "/opd/token", icon: "token", cta: "primary", title: "Token desk", element: <TokenDesk />, description: "Receptionist issues a token number." },
    { path: "/opd/triage", icon: "triage", title: "Triage", element: <TriageDesk />, description: "Nurse sets the urgency level." },
    { path: "/opd/doctor", icon: "doctor", title: "Doctor", element: <DoctorPanel />, description: "Doctor presses Call next." },
    { path: "/opd/hall", icon: "hall", title: "Hall screen", element: <HallScreen />, bare: true, description: "Waiting hall TV, Urdu and English. Opens full screen." },
    { path: "/opd/bottleneck", icon: "bottleneck", title: "Bottleneck", element: <Bottleneck />, description: "Max flow and min cut of the hospital." },
    { path: "/opd/followups", icon: "followups", title: "Follow ups", element: <Followups />, description: "Book follow up slots with greedy or DP." },
  ],
};
