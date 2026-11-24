import {
  Briefcase,
  CalendarClock,
  ChartNoAxesCombined,
  FileSearch,
  Gauge,
  Link2,
  type LucideIcon,
  Map,
  Network,
  Scale,
  ScanSearch,
  Tags,
  Target,
  VolumeX,
} from "lucide-react";

export type NavItem = { href: string; n?: number; uk: string; en: string; icon: LucideIcon; flagship?: boolean };
export type NavGroup = { uk: string; en: string; items: NavItem[] };

/** The console's eleven sections, grouped by the job they do. Numbers are the console's tab numbers. */
export const NAV: NavGroup[] = [
  {
    uk: "Огляд",
    en: "Overview",
    items: [{ href: "/", uk: "Національна картина", en: "National picture", icon: Map }],
  },
  {
    uk: "Розслідування",
    en: "Investigate",
    items: [
      { href: "/xray", n: 10, uk: "Рентген тендера", en: "Tender X-ray", icon: ScanSearch, flagship: true },
      { href: "/registers", n: 5, uk: "Реєстри", en: "Registers", icon: FileSearch },
      { href: "/forecast", uk: "Прогноз санкцій", en: "Sanction forecast", icon: CalendarClock },
    ],
  },
  {
    uk: "Скринінг",
    en: "Screens",
    items: [
      { href: "/linked-bidders", n: 1, uk: "Пов'язані учасники", en: "Linked bidders", icon: Link2 },
      { href: "/quiet-markets", n: 3, uk: "Тихі ринки", en: "Quiet markets", icon: VolumeX },
      { href: "/favoritism", n: 6, uk: "Фаворитизм", en: "Favoritism", icon: Target },
      { href: "/subcontracting", n: 7, uk: "Субпідряд", en: "Subcontracting", icon: Network },
    ],
  },
  {
    uk: "Нагляд",
    en: "Enforcement",
    items: [
      { href: "/amcu", n: 2, uk: "Перевірка АМКУ", en: "AMCU check", icon: Scale },
      { href: "/dasu-codes", n: 4, uk: "Коди ДАСУ", en: "DASU codes", icon: Tags },
      { href: "/review-priority", n: 8, uk: "Пріоритет перевірки", en: "Review priority", icon: Gauge },
    ],
  },
  {
    uk: "Метод",
    en: "Method",
    items: [{ href: "/models", n: 9, uk: "Якість моделей", en: "Model performance", icon: ChartNoAxesCombined }],
  },
  {
    uk: "Робочий простір",
    en: "Workspace",
    items: [{ href: "/workspace", uk: "Справи та моніторинг", en: "Cases & monitoring", icon: Briefcase }],
  },
];

export const ALL_ITEMS = NAV.flatMap((g) => g.items);
