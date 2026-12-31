import type { FormLayoutNode } from "@/lib/form-definition";

export function newLayoutId(): string {
  return crypto.randomUUID();
}

export function collectPlacedFieldIds(nodes: FormLayoutNode[]): Set<string> {
  const placed = new Set<string>();
  const walk = (items: FormLayoutNode[]) => {
    for (const node of items) {
      if (node.kind === "field") {
        placed.add(node.fieldId);
      } else {
        walk(node.children);
      }
    }
  };
  walk(nodes);
  return placed;
}

export function findLayoutNode(nodes: FormLayoutNode[], nodeId: string): FormLayoutNode | null {
  for (const node of nodes) {
    if (node.id === nodeId) {
      return node;
    }
    if (node.kind !== "field") {
      const nested = findLayoutNode(node.children, nodeId);
      if (nested) {
        return nested;
      }
    }
  }
  return null;
}

function mapNodes(
  nodes: FormLayoutNode[],
  mapper: (node: FormLayoutNode) => FormLayoutNode | null,
): FormLayoutNode[] {
  const next: FormLayoutNode[] = [];
  for (const node of nodes) {
    const mapped = mapper(node);
    if (mapped === null) {
      continue;
    }
    if (mapped.kind === "field") {
      next.push(mapped);
      continue;
    }
    next.push({ ...mapped, children: mapNodes(mapped.children, mapper) });
  }
  return next;
}

export function insertLayoutNode(
  nodes: FormLayoutNode[],
  parentId: string | null,
  node: FormLayoutNode,
): FormLayoutNode[] {
  if (parentId === null) {
    return [...nodes, node];
  }
  let inserted = false;
  const next = mapNodes(nodes, (current) => {
    if (current.kind !== "field" && current.id === parentId) {
      inserted = true;
      return { ...current, children: [...current.children, node] };
    }
    return current;
  });
  if (!inserted) {
    throw new Error("Choose a section, group or columns container.");
  }
  return next;
}

export function removeLayoutNode(nodes: FormLayoutNode[], nodeId: string): FormLayoutNode[] {
  return mapNodes(nodes, (node) => (node.id === nodeId ? null : node));
}

function moveInList(nodes: FormLayoutNode[], nodeId: string, direction: -1 | 1): FormLayoutNode[] {
  const index = nodes.findIndex((node) => node.id === nodeId);
  if (index >= 0) {
    const nextIndex = index + direction;
    if (nextIndex < 0 || nextIndex >= nodes.length) {
      return nodes;
    }
    const copy = [...nodes];
    const [moved] = copy.splice(index, 1);
    copy.splice(nextIndex, 0, moved);
    return copy;
  }
  return nodes.map((node) => {
    if (node.kind === "field") {
      return node;
    }
    return { ...node, children: moveInList(node.children, nodeId, direction) };
  });
}

export function moveLayoutNode(
  nodes: FormLayoutNode[],
  nodeId: string,
  direction: -1 | 1,
): FormLayoutNode[] {
  return moveInList(nodes, nodeId, direction);
}

export function updateLayoutNode(
  nodes: FormLayoutNode[],
  nodeId: string,
  patch: Partial<FormLayoutNode>,
): FormLayoutNode[] {
  return mapNodes(nodes, (node) =>
    node.id === nodeId ? ({ ...node, ...patch } as FormLayoutNode) : node,
  );
}
