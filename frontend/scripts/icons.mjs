// Phosphor (MIT) to'plamidan faqat ishlatiladigan ikonlarni components/icons.tsx ga ko'chiradi.
// To'liq paket har bir ikonning olti xil qalinligini brauzerga yuklaydi, bu yerda esa bittasi qoladi.
// Yangi ikon kerak bo'lsa ro'yxatga qo'shing va ishga tushiring: npm run icons
import { writeFileSync } from "node:fs";

const DUOTONE = {
  AlertTriangle: "Warning", Award: "Medal", Ban: "Prohibit", Bell: "Bell", Building: "BuildingOffice",
  BuildingCommunity: "Bank", BuildingSkyscraper: "TreeStructure", CalendarEvent: "CalendarDots", CalendarStats: "CalendarCheck",
  ChartBar: "ChartBar", Checklist: "ListChecks", CircleCheck: "CheckCircle", ClipboardCheck: "ClipboardText", ClipboardList: "Notebook",
  ClipboardOff: "FileDashed", Clock: "Clock", CloudUpload: "CloudArrowUp", Coins: "Coins", Copy: "Copy", CornerUpLeft: "ArrowUUpLeft",
  DeviceDesktop: "Desktop", Download: "DownloadSimple", ExternalLink: "ArrowSquareOut", Eye: "Eye", EyeOff: "EyeSlash", File: "File",
  FileDescription: "Stamp", FileSpreadsheet: "FileXls", FileText: "FileText", FileTypePdf: "FilePdf", FileUpload: "FileArrowUp",
  Flag3: "Path", Gauge: "Gauge", Gift: "Gift", History: "ClockCounterClockwise", Hourglass: "HourglassMedium", Inbox: "Tray",
  InfoCircle: "Info", Key: "Key", LayoutDashboard: "SquaresFour", Link: "LinkSimple", Lock: "Lock", LockOpen: "LockOpen",
  Logout: "SignOut", Mail: "EnvelopeSimple", MapQuestion: "Compass", Moon: "MoonStars", Paperclip: "Paperclip", Pencil: "PencilSimple",
  Photo: "Image", PlugConnectedX: "Plugs", Printer: "Printer", Refresh: "ArrowsClockwise", ReportAnalytics: "Presentation",
  Scale: "Scales", School: "GraduationCap", Settings: "GearSix", ShieldCheck: "ShieldCheck", ShieldLock: "Fingerprint",
  ShieldOff: "ShieldSlash", Stars: "Crown", Sun: "Sun", Tag: "Tag", Trash: "Trash", Trophy: "Trophy", TrophyOff: "Ranking",
  Umbrella: "Umbrella", Upload: "UploadSimple", User: "User", UserCheck: "UserCheck", UserCircle: "UserCircle", UserOff: "UserMinus",
  UserPlus: "UserPlus", UserStar: "UserFocus", Users: "UsersThree", World: "Globe",
  // Yo'nalishlar va shaxsiy ish reja
  Book: "BookOpenText", Microscope: "Microscope", Planet: "GlobeHemisphereEast", Heart: "HandHeart", Crown: "Crown",
  Teacher: "ChalkboardTeacher", Mentor: "Handshake", Certificate: "Certificate", Target: "Target", Send: "PaperPlaneTilt",
  Message: "ChatCircleText", Hand: "HandWaving", Trend: "TrendUp", Pulse: "Pulse", Signature: "Signature",
};
const BOLD = {
  ArrowLeft: "ArrowLeft", ArrowNarrowRight: "ArrowRight", ArrowRight: "ArrowRight", Check: "Check", ChevronDown: "CaretDown",
  ChevronLeft: "CaretLeft", ChevronRight: "CaretRight", ChevronsLeft: "CaretDoubleLeft", Dots: "DotsThree", Loader2: "CircleNotch",
  Plus: "Plus", Search: "MagnifyingGlass", X: "X",
};

const attrs = ({ d, opacity }) => (opacity ? `<path className="duo" d="${d}" />` : `<path d="${d}" />`);
function paths(node) {
  if (node.type === "path") return attrs(node.props);
  return [node.props.children].flat().filter(Boolean).map(paths).join("");
}

const lines = [];
for (const [set, weight] of [[DUOTONE, "duotone"], [BOLD, "bold"]]) {
  for (const [name, source] of Object.entries(set)) {
    const { default: weights } = await import(`@phosphor-icons/react/dist/defs/${source}.es.js`).catch(() =>
      import(new URL(`../node_modules/@phosphor-icons/react/dist/defs/${source}.es.js`, import.meta.url)));
    lines.push(`export const Icon${name} = icon(<>${paths(weights.get(weight))}</>);`);
  }
}

writeFileSync(
  new URL("../components/icons.tsx", import.meta.url),
  `// Avtomatik yaratilgan: scripts/icons.mjs. Ikonlar - Phosphor (MIT).
import type { ComponentType, ReactNode, SVGProps } from "react";

export type Icon = ComponentType<{ size?: number } & Omit<SVGProps<SVGSVGElement>, "size">>;

function icon(body: ReactNode): Icon {
  return function IconSvg({ size = 20, ...rest }) {
    return (
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width={size} height={size} fill="currentColor" aria-hidden {...rest}>
        {body}
      </svg>
    );
  };
}

${lines.sort().join("\n")}
`,
);
console.log(`${lines.length} ta ikon`);
