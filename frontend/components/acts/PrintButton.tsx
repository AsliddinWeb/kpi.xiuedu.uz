"use client";

import { IconPrinter } from "@/components/icons";
import Button from "@/components/ui/Button";

export default function PrintButton({ label }: { label: string }) {
  return <Button tone="outline" icon={IconPrinter} onClick={() => window.print()}>{label}</Button>;
}
