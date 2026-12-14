import { useEffect, useRef, useState } from "react";
import { Building2, Check, ChevronsUpDown, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils.js";
import { searchInstitutions } from "@/api.js";
import { COUNTRY_OPTIONS, countryName } from "@/lib/countries.js";
import { Button } from "@/components/ui/button.jsx";
import { Input } from "@/components/ui/input.jsx";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover.jsx";
import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from "@/components/ui/command.jsx";
import Combobox from "@/components/Combobox.jsx";

/**
 * Search universities and colleges worldwide (ROR registry, via our backend).
 *
 * value: { ror_id, name, country_code } | { name, country_code } (typed in) | null
 * onChange(value): same shape.
 * allowTyped: offer "Not listed? Type it" with a name + country (forms only, not filters).
 */
export default function InstitutionPicker({
  id,
  value,
  onChange,
  placeholder = "Search your university or college",
  invalid,
  allowTyped = true,
  allowClear = true,
  clearLabel = "Clear",
  className,
}) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [state, setState] = useState({ status: "idle", items: [], error: "" });
  const [typing, setTyping] = useState(Boolean(value && !value.ror_id && value.name));
  const seq = useRef(0);

  useEffect(() => {
    const term = q.trim();
    if (term.length < 2) {
      setState({ status: "idle", items: [], error: "" });
      return undefined;
    }
    const mine = ++seq.current;
    setState((s) => ({ ...s, status: "loading" }));
    const t = setTimeout(() => {
      searchInstitutions(term).then(
        (d) => mine === seq.current && setState({ status: "ok", items: d.institutions || [], error: "" }),
        (e) => mine === seq.current && setState({ status: "error", items: [], error: e.message })
      );
    }, 300);
    return () => clearTimeout(t);
  }, [q]);

  const label = value?.name
    ? `${value.name}${value.country_code ? ` · ${countryName(value.country_code)}` : ""}`
    : "";

  if (typing && allowTyped) {
    return (
      <div className={cn("grid gap-2", className)}>
        <Input
          id={id}
          value={value?.name || ""}
          maxLength={150}
          aria-invalid={invalid || undefined}
          placeholder="Your institution's full name"
          onChange={(e) => onChange({ name: e.target.value, country_code: value?.country_code || "" })}
        />
        <Combobox
          id={`${id}-country`}
          options={COUNTRY_OPTIONS}
          value={value?.country_code || ""}
          onChange={(c) => onChange({ name: value?.name || "", country_code: c })}
          placeholder="Country"
          searchPlaceholder="Search countries…"
          emptyText="No match."
          invalid={invalid}
        />
        <button
          type="button"
          className="justify-self-start text-sm font-medium text-accent-600 underline-offset-4 hover:underline"
          onClick={() => {
            setTyping(false);
            onChange(null);
          }}
        >
          Search the list instead
        </button>
      </div>
    );
  }

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          id={id}
          type="button"
          variant="outline"
          role="combobox"
          aria-expanded={open}
          aria-invalid={invalid || undefined}
          className={cn("h-11 w-full min-w-0 justify-between bg-surface font-normal sm:h-9", className)}
        >
          <span className={cn("truncate", !label && "text-muted-foreground")}>{label || placeholder}</span>
          <ChevronsUpDown className="opacity-50" />
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-(--radix-popover-trigger-width) min-w-72 p-0" align="start">
        <Command shouldFilter={false}>
          <CommandInput placeholder="Type a name, e.g. IIT Madras or Universitas Indonesia" value={q} onValueChange={setQ} />
          <CommandList>
            {state.status === "loading" && (
              <div className="flex items-center gap-2 px-3 py-4 text-sm text-ink-3" role="status">
                <Loader2 className="size-4 animate-spin" aria-hidden="true" /> Searching…
              </div>
            )}
            {state.status === "error" && (
              <p className="px-3 py-4 text-sm text-ink-2" role="alert">
                {state.error}
              </p>
            )}
            {state.status === "idle" && (
              <p className="px-3 py-4 text-sm text-ink-3">Type at least 2 letters. Covers universities worldwide.</p>
            )}
            {state.status === "ok" && <CommandEmpty>No match. Try the full name.</CommandEmpty>}
            <CommandGroup>
              {allowClear && value && (
                <CommandItem
                  value="__clear"
                  onSelect={() => {
                    onChange(null);
                    setOpen(false);
                  }}
                >
                  <span className="text-ink-2">{clearLabel}</span>
                </CommandItem>
              )}
              {state.items.map((o) => (
                <CommandItem
                  key={o.ror_id}
                  value={o.ror_id}
                  onSelect={() => {
                    onChange({ ror_id: o.ror_id, name: o.name, country_code: o.country_code });
                    setOpen(false);
                  }}
                >
                  <Check className={cn(value?.ror_id === o.ror_id ? "opacity-100" : "opacity-0")} />
                  <span className="min-w-0">
                    <span className="block truncate">{o.name}</span>
                    <span className="block truncate text-xs text-ink-3">
                      {[o.city, o.country].filter(Boolean).join(", ")}
                    </span>
                  </span>
                </CommandItem>
              ))}
              {allowTyped && (
                <CommandItem
                  value="__typed"
                  onSelect={() => {
                    setTyping(true);
                    setOpen(false);
                    onChange({ name: q.trim(), country_code: "" });
                  }}
                >
                  <Building2 className="opacity-60" />
                  <span className="text-ink-2">Not listed? Type it in</span>
                </CommandItem>
              )}
            </CommandGroup>
          </CommandList>
        </Command>
        <p className="border-t border-rule px-3 py-2 text-xs text-ink-3">
          List from{" "}
          <a href="https://ror.org" target="_blank" rel="noreferrer" className="underline">
            ROR
          </a>
          , the open registry of research organisations.
        </p>
      </PopoverContent>
    </Popover>
  );
}

/** Body fields for the API from a picker value. */
export function institutionBody(value) {
  if (!value || !value.name) return { institution: null };
  return value.ror_id
    ? { institution: { ror_id: value.ror_id, name: value.name, country_code: value.country_code || null } }
    : { institution: { name: value.name.trim(), country_code: value.country_code || null } };
}

/** Picker value from a stored profile/report. */
export function institutionFromProfile(p) {
  if (!p?.college) return null;
  return p.college_ror_id
    ? { ror_id: p.college_ror_id, name: p.college, country_code: p.college_country }
    : { name: p.college, country_code: p.college_country || "" };
}
