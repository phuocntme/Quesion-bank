export function reorderItems<T>(items: T[], fromIndex: number, toIndex: number): T[] {
  if (
    fromIndex === toIndex ||
    fromIndex < 0 ||
    toIndex < 0 ||
    fromIndex >= items.length ||
    toIndex >= items.length
  ) {
    return items.slice();
  }
  const next = items.slice();
  const [moved] = next.splice(fromIndex, 1);
  next.splice(toIndex, 0, moved);
  return next;
}

export function syncBlockIds(
  existingIds: string[],
  targetLength: number,
  section: string,
  nextId: () => string,
): string[] {
  if (existingIds.length === targetLength) {
    return existingIds;
  }
  if (existingIds.length > targetLength) {
    return existingIds.slice(0, targetLength);
  }
  const next = existingIds.slice();
  while (next.length < targetLength) {
    next.push(`${section}-${nextId()}`);
  }
  return next;
}
