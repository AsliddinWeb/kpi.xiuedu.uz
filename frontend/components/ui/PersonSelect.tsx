"use client";

import { useTranslations } from "next-intl";
import { useId } from "react";
import { inputClass } from "./kit";

export type PersonOption = { id: number; full_name: string };

/** Yuzlab xodim orasidan ism yozib tanlash (brauzerning o'z ro'yxati, qo'shimcha kutubxonasiz). */
export default function PersonSelect({
  people,
  text,
  onText,
  onPick,
}: {
  people: PersonOption[];
  text: string;
  onText: (text: string) => void;
  onPick: (id: number | null) => void;
}) {
  const t = useTranslations("ui");
  const listId = useId();
  return (
    <>
      <input
        data-autofocus
        list={listId}
        value={text}
        placeholder={t("typeName")}
        onChange={(e) => {
          onText(e.target.value);
          onPick(people.find((p) => p.full_name === e.target.value)?.id ?? null);
        }}
        className={inputClass}
      />
      <datalist id={listId}>{people.map((p) => <option key={p.id} value={p.full_name} />)}</datalist>
    </>
  );
}
