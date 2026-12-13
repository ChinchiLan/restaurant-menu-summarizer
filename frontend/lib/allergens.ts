// Annex II of EU Regulation 1169/2011. Numbers follow Czech menu conventions.
export const ALLERGENS = [
  { id: 1, name: "Cereals containing gluten" },
  { id: 2, name: "Crustaceans" },
  { id: 3, name: "Eggs" },
  { id: 4, name: "Fish" },
  { id: 5, name: "Peanuts" },
  { id: 6, name: "Soybeans" },
  { id: 7, name: "Milk" },
  { id: 8, name: "Nuts" },
  { id: 9, name: "Celery" },
  { id: 10, name: "Mustard" },
  { id: 11, name: "Sesame" },
  { id: 12, name: "Sulphur dioxide and sulphites" },
  { id: 13, name: "Lupin" },
  { id: 14, name: "Molluscs" },
] as const;

export function allergenName(id: string) {
  return (
    ALLERGENS.find((allergen) => String(allergen.id) === id)?.name ??
    "Unavailable"
  );
}
