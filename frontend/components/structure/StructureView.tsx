"use client";

import { IconBuilding, IconBuildingCommunity, IconChevronDown, IconPencil, IconPlus, IconTeacher, IconTrash } from "@/components/icons";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import Button from "@/components/ui/Button";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import { Card, EmptyState, Field, IconTile, inputClass, PageHeader, Pill } from "@/components/ui/kit";
import Overlay from "@/components/ui/Overlay";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/client";
import type { Department, DepartmentType, Position } from "@/lib/departments";

type Dialog =
  | { kind: "department"; department: Department | null; parentId?: number }
  | { kind: "position"; departmentId: number; position: Position | null }
  | { kind: "delete"; path: string; name: string };

const ORDER: DepartmentType[] = ["faculty", "kafedra", "administrative"];
const TONE = { faculty: "accent", kafedra: "success", administrative: "neutral" } as const;
const TYPE = {
  faculty: { icon: IconBuildingCommunity, color: "var(--c-methodical)" },
  kafedra: { icon: IconTeacher, color: "var(--c-international)" },
  administrative: { icon: IconBuilding, color: "var(--c-science)" },
};

export default function StructureView({ initial }: { initial: Department[] }) {
  const t = useTranslations("structure");
  const toast = useToast();
  const [departments, setDepartments] = useState(initial);
  const [dialog, setDialog] = useState<Dialog | null>(null);
  const [open, setOpen] = useState<Set<number>>(new Set());

  async function done(message = t("saved")) {
    setDepartments(await api<Department[]>("/departments"));
    setDialog(null);
    toast.ok(message);
  }

  function toggle(id: number) {
    const next = new Set(open);
    if (!next.delete(id)) next.add(id);
    setOpen(next);
  }

  const childrenOf = (id: number | null) => departments.filter((d) => d.parent_department_id === id).sort((a, b) => ORDER.indexOf(a.department_type) - ORDER.indexOf(b.department_type) || a.name.localeCompare(b.name));

  function render(list: Department[], depth: number) {
    return (
      <ul className={depth ? "ml-4 border-l border-border pl-2 sm:ml-7 sm:pl-3" : "divide-y divide-border"}>
        {list.map((d, i) => {
          const children = childrenOf(d.id);
          const own = d.positions.filter((p) => p.department_id === d.id);
          return (
            <li key={d.id}>
              {depth === 0 && d.department_type !== list[i - 1]?.department_type && (
                <h2 className={`bg-surface-alt/60 px-5 py-2.5 text-[13px] font-semibold text-text-2 ${i === 0 ? "rounded-t-lg" : ""}`}>{t(`groups.${d.department_type}`)} ({list.filter((x) => x.department_type === d.department_type).length})</h2>
              )}
              <div className="group flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2.5 transition-colors hover:bg-surface-alt/60 sm:px-5">
                <button type="button" aria-expanded={open.has(d.id)} onClick={() => toggle(d.id)} className="flex min-w-0 flex-1 basis-56 items-center gap-3 text-left">
                  <IconChevronDown size={15} className={`shrink-0 text-text-3 transition-transform ${open.has(d.id) ? "" : "-rotate-90"}`} />
                  <IconTile icon={TYPE[d.department_type].icon} color={TYPE[d.department_type].color} size={40} />
                  <span className="text-[15px] font-semibold text-text-1">{d.name}</span>
                </button>
                <Pill tone={TONE[d.department_type]}>{t(`types.${d.department_type}`)}</Pill>
                <span className="w-24 text-right text-xs text-text-3">{t("positionsCount", { count: own.length })}</span>
                <span className="flex">
                  <button type="button" aria-label={t("edit")} title={t("edit")} onClick={() => setDialog({ kind: "department", department: d })} className="rounded-full p-2.5 text-text-3 hover:bg-surface-alt hover:text-text-1"><IconPencil size={16} /></button>
                  <button type="button" aria-label={t("delete")} title={t("delete")} onClick={() => setDialog({ kind: "delete", path: `/departments/${d.id}`, name: d.name })} className="rounded-full p-2.5 text-text-3 hover:bg-danger-soft hover:text-danger"><IconTrash size={16} /></button>
                </span>
              </div>
              {open.has(d.id) && (
                <div className="animate-fade-up pb-2">
                  <ul className="ml-[4.6rem] space-y-1 pr-4">
                    {own.map((p) => (
                      <li key={p.id} className="flex items-center gap-2 text-sm text-text-2">
                        <span className="min-w-0 flex-1">{p.title}{p.bonus_fund != null && <span className="ml-2 text-xs text-text-3">{t("fund", { n: p.bonus_fund.toLocaleString("ru-RU") })}</span>}</span>
                        <button type="button" aria-label={t("editPosition")} onClick={() => setDialog({ kind: "position", departmentId: d.id, position: p })} className="rounded-sm p-3 text-text-3 hover:text-text-1"><IconPencil size={15} /></button>
                        <button type="button" aria-label={t("delete")} onClick={() => setDialog({ kind: "delete", path: `/positions/${p.id}`, name: p.title })} className="rounded-sm p-3 text-text-3 hover:text-danger"><IconTrash size={15} /></button>
                      </li>
                    ))}
                    <li className="flex flex-wrap gap-1 pt-1">
                      <Button size="sm" tone="ghost" icon={IconPlus} onClick={() => setDialog({ kind: "position", departmentId: d.id, position: null })}>{t("addPosition")}</Button>
                      <Button size="sm" tone="ghost" icon={IconPlus} onClick={() => setDialog({ kind: "department", department: null, parentId: d.id })}>{t("addChild")}</Button>
                    </li>
                  </ul>
                  {children.length > 0 && render(children, depth + 1)}
                </div>
              )}
            </li>
          );
        })}
      </ul>
    );
  }

  return (
    <div>
      <PageHeader title={t("heading")} hint={t("hint")}><Button icon={IconPlus} onClick={() => setDialog({ kind: "department", department: null })}>{t("addDepartment")}</Button></PageHeader>
      <Card>{departments.length === 0 ? <EmptyState icon={IconBuildingCommunity} title={t("emptyTitle")} hint={t("emptyHint")} /> : render(childrenOf(null), 0)}</Card>
      {dialog?.kind === "department" && <DepartmentDialog {...dialog} departments={departments} onClose={() => setDialog(null)} onDone={() => done()} />}
      {dialog?.kind === "position" && <PositionDialog {...dialog} onClose={() => setDialog(null)} onDone={() => done()} />}
      {dialog?.kind === "delete" && (
        <ConfirmDialog
          title={t("deleteTitle", { name: dialog.name })}
          text={t("deleteHint")}
          label={t("delete")}
          onClose={() => setDialog(null)}
          onConfirm={async () => {
            await api(dialog.path, { method: "DELETE" });
            await done(t("deleted", { name: dialog.name }));
          }}
        />
      )}
    </div>
  );
}

function useSave(onDone: () => Promise<void>) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  return {
    busy,
    save: async (event: FormEvent, request: () => Promise<unknown>) => {
      event.preventDefault();
      setBusy(true);
      try {
        await request();
        await onDone();
      } catch (error) {
        toast.fail(error);
        setBusy(false);
      }
    },
  };
}

function DepartmentDialog({ department, parentId, departments, onClose, onDone }: { department: Department | null; parentId?: number; departments: Department[]; onClose: () => void; onDone: () => Promise<void> }) {
  const t = useTranslations("structure");
  const tu = useTranslations("ui");
  const { busy, save } = useSave(onDone);
  const [name, setName] = useState(department?.name ?? "");
  const [type, setType] = useState<DepartmentType>(department?.department_type ?? (parentId ? "kafedra" : "administrative"));
  const [parent, setParent] = useState(String(department?.parent_department_id ?? parentId ?? ""));

  // Bo'linma o'zining ichidagi bo'linmaga bo'ysuna olmaydi.
  const excluded = new Set(department ? [department.id] : []);
  for (let size = -1; size !== excluded.size; ) {
    size = excluded.size;
    for (const d of departments) if (d.parent_department_id && excluded.has(d.parent_department_id)) excluded.add(d.id);
  }
  const json = { name: name.trim(), department_type: type, parent_department_id: parent ? Number(parent) : null };

  return (
    <Overlay title={t(department ? "editDepartment" : "newDepartment")} variant="dialog" onClose={onClose}>
      <form onSubmit={(e) => save(e, () => (department ? api(`/departments/${department.id}`, { method: "PATCH", json }) : api("/departments", { method: "POST", json })))} className="space-y-4">
        <Field label={t("namePlaceholder")}><input data-autofocus required maxLength={255} value={name} onChange={(e) => setName(e.target.value)} className={inputClass} /></Field>
        <Field label={t("type")}><select value={type} onChange={(e) => setType(e.target.value as DepartmentType)} className={inputClass}>{(["faculty", "kafedra", "administrative"] as const).map((x) => <option key={x} value={x}>{t(`types.${x}`)}</option>)}</select></Field>
        <Field label={t("parentLabel")} hint={type === "kafedra" && !parent ? t("kafedraNoParentHint") : undefined}><select value={parent} onChange={(e) => setParent(e.target.value)} className={inputClass}><option value="">{t("noParent")}</option>{departments.filter((d) => !excluded.has(d.id)).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></Field>
        <div className="flex justify-end gap-2"><Button tone="ghost" onClick={onClose}>{tu("cancel")}</Button><Button type="submit" busy={busy} disabled={!name.trim()}>{tu("save")}</Button></div>
      </form>
    </Overlay>
  );
}

function PositionDialog({ departmentId, position, onClose, onDone }: { departmentId: number; position: Position | null; onClose: () => void; onDone: () => Promise<void> }) {
  const t = useTranslations("structure");
  const tu = useTranslations("ui");
  const { busy, save } = useSave(onDone);
  const [title, setTitle] = useState(position?.title ?? "");
  const [fund, setFund] = useState(position?.bonus_fund != null ? String(position.bonus_fund) : "");
  const [minimal, setMinimal] = useState(position?.minimal_score != null ? String(position.minimal_score) : "");
  const json = { title: title.trim(), bonus_fund: fund ? Number(fund) : null, minimal_score: minimal ? Number(minimal) : null };
  return (
    <Overlay title={t(position ? "editPosition" : "addPosition")} variant="dialog" onClose={onClose}>
      <form onSubmit={(e) => save(e, () => (position ? api(`/positions/${position.id}`, { method: "PATCH", json }) : api(`/departments/${departmentId}/positions`, { method: "POST", json })))} className="space-y-4">
        <Field label={t("positionTitleLabel")}><input data-autofocus required maxLength={255} value={title} onChange={(e) => setTitle(e.target.value)} className={inputClass} /></Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("bonusFund")}><input type="number" min={0} value={fund} onChange={(e) => setFund(e.target.value)} className={inputClass} /></Field>
          <Field label={t("minimalScore")}><input type="number" min={0} max={110} step="0.1" value={minimal} onChange={(e) => setMinimal(e.target.value)} className={inputClass} /></Field>
        </div>
        <div className="flex justify-end gap-2"><Button tone="ghost" onClick={onClose}>{tu("cancel")}</Button><Button type="submit" busy={busy} disabled={!title.trim()}>{tu("save")}</Button></div>
      </form>
    </Overlay>
  );
}
