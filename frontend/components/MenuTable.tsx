import { allergenName } from "@/lib/allergens";
import type { MenuItem } from "@/types/menu";
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

const money = new Intl.NumberFormat("cs-CZ", {
  style: "currency",
  currency: "CZK",
  maximumFractionDigits: 2,
});

export function MenuTable({ items }: { items: MenuItem[] }) {
  return (
    <Table className="table-fixed">
      <TableCaption className="sr-only">
        Extracted daily menu. Unknown values are marked unavailable.
      </TableCaption>
      <TableHeader>
        <TableRow className="bg-muted/60 hover:bg-muted/60">
          <TableHead className="w-[46%] pl-4 sm:pl-6 md:w-[32%]">
            Meal
          </TableHead>
          <TableHead className="hidden md:table-cell md:w-[16%]">
            Category
          </TableHead>
          <TableHead className="hidden md:table-cell md:w-[14%]">
            Portion
          </TableHead>
          <TableHead className="w-[29%] md:w-[22%]">Allergens</TableHead>
          <TableHead className="w-[25%] pr-4 text-right sm:pr-6 md:w-[16%]">
            Price
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {items.map((item, index) => (
          <TableRow key={`${index}-${item.name}`}>
            <TableCell className="py-5 pl-4 align-top break-words whitespace-normal sm:pl-6">
              <span
                lang="cs"
                className="font-serif text-base leading-6 sm:text-lg"
              >
                {item.name}
              </span>
              <span className="mt-2 block text-xs leading-5 text-muted-foreground md:hidden">
                <span lang="cs">{item.category}</span> ·{" "}
                {item.weight || "Portion unavailable"}
              </span>
            </TableCell>
            <TableCell
              lang="cs"
              className="hidden align-top whitespace-normal text-muted-foreground md:table-cell"
            >
              {item.category}
            </TableCell>
            <TableCell className="hidden align-top whitespace-normal text-muted-foreground md:table-cell">
              {item.weight || "Unavailable"}
            </TableCell>
            <TableCell className="align-top text-xs leading-5 break-words whitespace-normal text-muted-foreground">
              {item.allergens === null ? (
                "Unavailable"
              ) : item.allergens.length === 0 ? (
                "None listed"
              ) : (
                <span
                  aria-label={item.allergens
                    .map((id) => `${id}: ${allergenName(id)}`)
                    .join(", ")}
                  title={item.allergens
                    .map((id) => `${id}: ${allergenName(id)}`)
                    .join(", ")}
                >
                  {item.allergens.join(", ")}
                </span>
              )}
            </TableCell>
            <TableCell className="pr-4 text-right align-top font-medium whitespace-normal tabular-nums sm:pr-6">
              {item.price === null ? (
                <span className="text-xs font-normal text-muted-foreground">
                  Unavailable
                </span>
              ) : (
                money.format(item.price)
              )}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
