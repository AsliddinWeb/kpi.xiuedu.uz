"use client";

import { IconChevronDown, IconInfoCircle, IconPencil, IconRefresh, IconUserPlus, IconUsers, IconX } from "@/components/icons";
import { useLocale, useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useState } from "react";
import Button from "@/components/ui/Button";
import { Avatar, Card, EmptyState, IconTile, inputClass, Notice, PageHeader, Pill } from "@/components/ui/kit";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import Overlay from "@/components/ui/Overlay";
import Segmented from "@/components/ui/Segmented";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import { fmtScore, parseScore } from "@/lib/format";
import { plain } from "@/lib/search";
import { CATEGORY_ICON, categoryColor, tone } from "@/lib/tones";
import type { CategoryCode, PositionNorm, Responsible, Template, TemplateSummary } from "@/lib/types";
import TemplateEditor from "./TemplateEditor";

type Person = { id: number; full_name: string; role: string; department: string | null };

/** Nizomning ikki jadvali (darajali / darajasiz) asl tuzilishida: yo'nalish, band, bandcha. */
export default function TemplatesView({
  templates,
  archive,
  ownTrack,
  isAdmin,
  responsibles,
  norms,
  people,
}: {
  templates: Template[];
  archive: TemplateSummary[];
  ownTrack: string | null;
  isAdmin: boolean;
  responsibles: Responsible[] | null;
  norms: PositionNorm[] | null;
  people: Person[];
}) {
  const t = useTranslations("nizom");
  const tt = useTranslations("track");
  const locale = useLocale();
  const toast = useToast();
  const router = useRouter();
  const [track, setTrack] = useState<string>(templates.find((x) => x.track === ownTrack)?.track ?? templates[0]?.track ?? "titled");
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const template = templates.find((x) => x.track === track);

  async function ensure() {
    setBusy(true);
    try {
      await api("/kpi-templates/ensure", { method: "POST" });
      toast.ok(t("ensured"));
      router.refresh();
    } catch (error) {
      toast.fail(error);
    }
    setBusy(false);
  }

  return (
    <div className="space-y-5">
      <PageHeader title={t("title")} hint={t("hint")}>
        {isAdmin && <Button tone="outline" icon={IconRefresh} busy={busy} onClick={ensure}>{t("reassign")}</Button>}
      </PageHeader>

      {responsibles && <Responsibles initial={responsibles} people={people} editable={isAdmin} />}

      {locale !== "uz" && <Notice icon={IconInfoCircle}>{t("langNote")}</Notice>}
      {template ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <Segmented
              label={t("tables")}
              value={track}
              onChange={(value) => {
                setTrack(value);
                setEditing(false);
              }}
              items={templates.map((x) => ({ value: x.track ?? "", label: tt(x.track ?? "titled") }))}
            />
            {isAdmin && !editing && <Button tone="outline" icon={IconPencil} onClick={() => setEditing(true)}>{t("edit")}</Button>}
          </div>
          {editing ? (
            <TemplateEditor
              key={template.id}
              template={template}
              onClose={() => setEditing(false)}
              onSaved={() => {
                setEditing(false);
                router.refresh();
              }}
            />
          ) : (
            <TemplateTree key={template.id} template={template} />
          )}
        </>
      ) : (
        <Card><EmptyState icon={IconUsers} title={t("noTemplates")} /></Card>
      )}

      {norms && <Norms initial={norms} editable={isAdmin} />}

      {archive.length > 0 && (
        <Card className="p-5">
          <h2 className="text-base font-bold tracking-tight text-text-1">{t("archive")}</h2>
          <ul className="mt-2 divide-y divide-border text-sm">
            {archive.map((a) => (
              <li key={a.id} className="flex flex-wrap justify-between gap-2 py-2.5">
                <span className="text-text-1">{a.name}</span>
                <span className="text-text-3">{a.academic_year}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}

function TemplateTree({ template }: { template: Template }) {
  const t = useTranslations("nizom");
  const ts = useTranslations("slot");
  const [open, setOpen] = useState<Set<number>>(new Set([template.categories[0]?.id]));

  return (
    <Card className="animate-fade-up overflow-hidden">
      <header className="flex flex-wrap items-baseline justify-between gap-2 border-b border-border px-5 py-4">
        <h2 className="text-base font-bold tracking-tight text-text-1">{template.name}</h2>
        <p className="text-sm text-text-2">{t("teachers", { n: template.teacher_count })}</p>
      </header>
      {template.categories.map((category, index) => {
        const isOpen = open.has(category.id);
        return (
          <section key={category.id} style={tone(categoryColor(category.code))} className="border-b border-border last:border-0">
            <button
              type="button"
              aria-expanded={isOpen}
              onClick={() => {
                const next = new Set(open);
                if (!next.delete(category.id)) next.add(category.id);
                setOpen(next);
              }}
              className={`group flex w-full items-center gap-4 px-5 py-4 text-left outline-none transition-colors focus-visible:bg-surface-alt sm:px-6 ${isOpen ? "bg-tone/[0.06]" : "hover:bg-surface-alt/60"}`}
            >
              <IconTile icon={CATEGORY_ICON[category.code ?? "methodical"]} size={46} />
              <span className="min-w-0 flex-1">
                <span className="block text-base font-bold tracking-tight text-text-1">{["I", "II", "III", "IV", "V"][index]}. {category.name}</span>
                <span className="text-[13px] text-text-2">{t("clauses", { n: category.indicators.length })}</span>
              </span>
              {category.is_bonus_category && <Pill tone="success">{t("bonus")}</Pill>}
              <span className="whitespace-nowrap text-lg font-extrabold tracking-tight text-tone">{t("points", { n: fmtScore(category.max_score) })}</span>
              <IconChevronDown size={18} className={`text-text-3 transition-transform duration-200 ${isOpen ? "rotate-180" : ""}`} />
            </button>
            <div className="reveal" data-open={isOpen}>
              <div>
                <ol>
                  {category.indicators.map((indicator) => (
                    <li key={indicator.id} className="border-t border-border px-5 py-4 sm:px-6">
                      <div className="flex items-start gap-4">
                        <span className="flex h-9 w-[46px] shrink-0 items-center justify-center rounded-[11px] bg-tone/10 text-[13px] font-bold text-tone">{indicator.number}</span>
                        <div className="min-w-0 flex-1">
                          <p className="text-[15px] font-medium leading-relaxed text-text-1">{indicator.name}</p>
                          {indicator.split_by_authors && <p className="mt-1 text-xs text-text-3">{t("split")}</p>}
                          {!!indicator.hints?.length && (
                            <div className="mt-3 rounded bg-surface-alt px-4 py-3">
                              <p className="text-xs font-semibold text-text-3">{t("hintsTitle")}</p>
                              <ul className="mt-1.5 space-y-1 text-sm leading-relaxed text-text-2">{indicator.hints.map((h) => <li key={h}>{h}</li>)}</ul>
                            </div>
                          )}
                          {indicator.sub_items.length > 0 && (
                            <ul className="mt-3 divide-y divide-border rounded bg-surface-alt px-4">
                              {indicator.sub_items.map((sub) => (
                                <li key={sub.id} className="flex items-start gap-3 py-2.5 text-sm">
                                  <span className="min-w-5 font-bold text-tone">{sub.letter ? `${sub.letter})` : "–"}</span>
                                  <span className="min-w-0 flex-1 leading-relaxed text-text-2">
                                    {sub.label}
                                    {sub.per_author_cap != null && <span className="block text-xs text-text-3">{t("authorCap", { n: fmtScore(sub.per_author_cap) })}</span>}
                                  </span>
                                  <span className="whitespace-nowrap tabular-nums text-text-2">{fmtScore(sub.max_score)}</span>
                                </li>
                              ))}
                            </ul>
                          )}
                          {category.code === "leadership" && <p className="mt-3 text-xs text-text-3">{t("leadership", { rector: ts("rector") })}</p>}
                        </div>
                        <span className="whitespace-nowrap text-sm font-bold tabular-nums text-text-1">{fmtScore(indicator.max_score)}</span>
                      </div>
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          </section>
        );
      })}
      <footer className="flex justify-between bg-surface-alt px-5 py-3.5 text-sm font-semibold text-text-1">
        <span>{t("total")}</span>
        <span className="tabular-nums">{t("points", { n: fmtScore(template.total_max_score) })}</span>
      </footer>
    </Card>
  );
}

function Responsibles({ initial, people, editable }: { initial: Responsible[]; people: Person[]; editable: boolean }) {
  const t = useTranslations("nizom");
  const tc = useTranslations("category");
  const tr = useTranslations("roles");
  const toast = useToast();
  const [list, setList] = useState(initial);
  const [adding, setAdding] = useState<CategoryCode | null>(null);
  const [removing, setRemoving] = useState<{ code: CategoryCode; id: number; name: string } | null>(null);
  const [query, setQuery] = useState("");

  async function save(code: CategoryCode, ids: number[]) {
    try {
      setList(await api<Responsible[]>(`/responsibles/${code}`, { method: "PUT", json: { user_ids: ids } }));
      toast.ok(t("responsibleSaved"));
      setAdding(null);
    } catch (error) {
      toast.fail(error);
    }
  }

  const current = list.find((r) => r.category_code === adding);
  const needle = plain(query);
  const candidates = people.filter(
    (p) => p.role !== "quality_control" && !current?.users.some((u) => u.id === p.id) && (!needle || plain(`${p.full_name} ${p.department ?? ""}`).includes(needle)),
  );

  return (
    <Card>
      <header className="border-b border-border px-5 py-4">
        <h2 className="text-base font-bold tracking-tight text-text-1">{t("responsibles")}</h2>
        <p className="mt-0.5 text-sm text-text-2">{t("responsiblesHint")}</p>
      </header>
      <ul className="grid sm:grid-cols-2">
        {list.map(({ category_code: code, users }) => (
          <li key={code} style={tone(categoryColor(code))} className="group border-b border-border px-5 py-4 sm:odd:border-r sm:[&:nth-last-child(-n+2)]:border-b-0">
            <div className="flex items-center justify-between gap-2">
              <p className="flex items-center gap-3 text-[15px] font-semibold text-text-1"><IconTile icon={CATEGORY_ICON[code]} size={40} />{tc(code)}</p>
              {editable && (
                <Button
                  size="sm"
                  tone="ghost"
                  icon={IconUserPlus}
                  onClick={() => {
                    setQuery("");
                    setAdding(code);
                  }}
                >
                  {t("assign")}
                </Button>
              )}
            </div>
            {users.length === 0 ? (
              <p className="mt-3 text-sm font-medium text-danger">{t("unassigned")}</p>
            ) : (
              <ul className="mt-3 space-y-2">
                {users.map((u) => (
                  <li key={u.id} className="flex items-center gap-2 text-sm text-text-2">
                    <Avatar name={u.full_name} size={30} />
                    <span className="min-w-0 flex-1 truncate font-medium text-text-1">{u.full_name}</span>
                    {editable && (
                      <button type="button" aria-label={t("unassign", { name: u.full_name })} onClick={() => setRemoving({ code, id: u.id, name: u.full_name })} className="-my-1.5 rounded-sm p-3 text-text-3 hover:bg-danger-soft hover:text-danger">
                        <IconX size={15} />
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
      {removing && (
        <ConfirmDialog
          title={t("unassign", { name: removing.name })}
          text={t("unassignText", { category: tc(removing.code) })}
          label={t("unassignDo")}
          onClose={() => setRemoving(null)}
          onConfirm={() => save(removing.code, (list.find((r) => r.category_code === removing.code)?.users ?? []).filter((x) => x.id !== removing.id).map((x) => x.id))}
        />
      )}
      {adding && (
        <Overlay title={t("assignTo", { category: tc(adding) })} variant="dialog" onClose={() => setAdding(null)}>
          <input data-autofocus type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("searchPerson")} aria-label={t("searchPerson")} className={inputClass} />
          <ul className="mt-3 max-h-80 divide-y divide-border overflow-y-auto">
            {candidates.slice(0, 60).map((p) => (
              <li key={p.id}>
                <button type="button" onClick={() => save(adding, [...(current?.users.map((u) => u.id) ?? []), p.id])} className="w-full rounded-sm px-2 py-2.5 text-left hover:bg-surface-alt">
                  <span className="block text-sm font-medium text-text-1">{p.full_name}</span>
                  <span className="text-xs text-text-3">{[tr(p.role), p.department].filter(Boolean).join(", ")}</span>
                </button>
              </li>
            ))}
            {candidates.length === 0 && <li className="py-8 text-center text-sm text-text-2">{t("noPerson")}</li>}
          </ul>
        </Overlay>
      )}
    </Card>
  );
}

function Norms({ initial, editable }: { initial: PositionNorm[]; editable: boolean }) {
  const t = useTranslations("nizom");
  const toast = useToast();
  const [norms, setNorms] = useState(initial);
  const [draft, setDraft] = useState<Record<string, string>>({});

  async function save(title: string) {
    const text = draft[title];
    if (text === undefined) return;
    const value = parseScore(text);
    if (text.trim() && (value === null || value <= 0 || value > 110)) {
      toast.warn(t("normRange"));
      return;
    }
    if (value === norms.find((n) => n.title === title)?.minimal_score) return;
    try {
      setNorms(await api<PositionNorm[]>("/positions/norms", { method: "PUT", json: { title, minimal_score: value } }));
      setDraft(({ [title]: _, ...rest }) => rest);
      toast.ok(t("normSaved"));
    } catch (error) {
      toast.fail(error);
    }
  }

  return (
    <Card>
      <header className="border-b border-border px-5 py-4">
        <h2 className="text-base font-bold tracking-tight text-text-1">{t("norms")}</h2>
        <p className="mt-0.5 max-w-3xl text-sm text-text-2">{t("normsHint")}</p>
      </header>
      {norms.length === 0 ? (
        <p className="px-5 py-6 text-sm text-text-2">{t("noNorms")}</p>
      ) : (
        <ul className="divide-y divide-border">
          {norms.map((n) => (
            <li key={n.title} className="flex flex-wrap items-center gap-3 px-5 py-3 text-sm">
              <span className="min-w-0 flex-1 basis-40 text-text-1">{n.title}</span>
              <span className="text-xs text-text-3">{t("teachers", { n: n.teacher_count })}</span>
              {editable ? (
                <input
                  inputMode="decimal"
                  aria-label={t("normFor", { title: n.title })}
                  value={draft[n.title] ?? (n.minimal_score == null ? "" : fmtScore(n.minimal_score))}
                  onChange={(e) => setDraft({ ...draft, [n.title]: e.target.value })}
                  onBlur={() => save(n.title)}
                  onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
                  placeholder={t("notSet")}
                  className={`${inputClass} !w-28 text-right tabular-nums`}
                />
              ) : (
                <b className="tabular-nums text-text-1">{n.minimal_score == null ? t("notSet") : fmtScore(n.minimal_score)}</b>
              )}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
