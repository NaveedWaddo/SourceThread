"use client";

import { validReportTitle } from "@/lib/report-contracts";

export function ReportTitleInput({ defaultValue, className }: { defaultValue: string; className: string }) {
  // Native maxLength counts UTF-16 units; the shared validator counts Unicode code points.
  return <input name="title" required defaultValue={defaultValue} className={className}
    onInput={event => event.currentTarget.setCustomValidity(validReportTitle(event.currentTarget.value)
      ? "" : "Enter a title of 1–120 characters without control characters.")} />;
}
