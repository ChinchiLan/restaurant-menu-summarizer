"use client";

import { ChevronDown } from "lucide-react";
import { ALLERGENS } from "@/lib/allergens";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";

interface Props {
  selected: number[];
  onChange: (selected: number[]) => void;
  disabled: boolean;
}

export function AllergenSelector({ selected, onChange, disabled }: Props) {
  return (
    <div className="space-y-2.5">
      <Label htmlFor="allergens">
        Exclude allergens{" "}
        <span className="font-normal text-muted-foreground">Optional</span>
      </Label>
      <Popover>
        <PopoverTrigger asChild>
          <Button
            id="allergens"
            type="button"
            variant="outline"
            disabled={disabled}
            aria-describedby="allergens-help"
            className="h-11 w-full justify-between rounded-sm bg-background/35 font-normal shadow-none"
          >
            {selected.length
              ? `${selected.length} allergen${selected.length === 1 ? "" : "s"} excluded`
              : "Select allergens to exclude"}
            <ChevronDown
              className="size-4 text-muted-foreground"
              aria-hidden="true"
            />
          </Button>
        </PopoverTrigger>
        <PopoverContent
          align="start"
          className="w-[min(22rem,calc(100vw-2rem))] p-3"
        >
          <fieldset disabled={disabled}>
            <legend className="px-2 pt-1 pb-3 text-sm font-semibold">
              Exclude meals containing
            </legend>
            <div className="max-h-64 space-y-0.5 overflow-y-auto">
              {ALLERGENS.map(({ id, name }) => (
                <Label
                  key={id}
                  htmlFor={`allergen-${id}`}
                  className="min-h-10 cursor-pointer gap-3 rounded-md px-2 py-2 leading-5 hover:bg-muted"
                >
                  <Checkbox
                    id={`allergen-${id}`}
                    checked={selected.includes(id)}
                    onCheckedChange={(checked) =>
                      onChange(
                        checked === true
                          ? [...selected, id].sort((a, b) => a - b)
                          : selected.filter((item) => item !== id),
                      )
                    }
                  />
                  <span>
                    <span className="mr-1.5 text-muted-foreground">{id}.</span>{" "}
                    {name}
                  </span>
                </Label>
              ))}
            </div>
            <div className="mt-3 border-t pt-2">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={!selected.length || disabled}
                onClick={() => onChange([])}
              >
                Clear selection
              </Button>
            </div>
          </fieldset>
        </PopoverContent>
      </Popover>
      <p
        id="allergens-help"
        className="text-xs leading-5 text-muted-foreground"
      >
        Meals with unavailable allergen details are excluded when a filter is
        selected.
      </p>
      {selected.length > 0 && (
        <p className="text-xs leading-5 text-primary">
          Excluding:{" "}
          {ALLERGENS.filter((a) => selected.includes(a.id))
            .map((a) => a.name)
            .join(", ")}
        </p>
      )}
    </div>
  );
}
