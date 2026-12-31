import { describe, expect, it } from "vitest";

import {
  collectPlacedFieldIds,
  insertLayoutNode,
  moveLayoutNode,
  removeLayoutNode,
  updateLayoutNode,
} from "./form-layout";
import type { FormLayoutNode } from "./form-definition";

const section: FormLayoutNode = {
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1",
  kind: "section",
  label: "Request",
  children: [
    {
      id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2",
      kind: "field",
      fieldId: "33333333-3333-4333-8333-333333333333",
      span: 12,
    },
    {
      id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3",
      kind: "group",
      label: "Amount",
      children: [],
    },
  ],
};

describe("form layout helpers", () => {
  it("inserts, reorders, updates and removes layout nodes", () => {
    const columns: FormLayoutNode = {
      id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa4",
      kind: "columns",
      count: 2,
      children: [],
    };
    const inserted = insertLayoutNode([section], section.id, columns);
    expect(inserted[0]?.kind).toBe("section");
    if (inserted[0]?.kind !== "section") {
      throw new Error("expected section");
    }
    expect(inserted[0].children.map((node) => node.kind)).toEqual(["field", "group", "columns"]);
    const moved = moveLayoutNode(inserted, columns.id, -1);
    if (moved[0]?.kind !== "section") {
      throw new Error("expected section");
    }
    expect(moved[0].children.map((node) => node.kind)).toEqual(["field", "columns", "group"]);
    const updated = updateLayoutNode(moved, columns.id, { count: 3 });
    const columnsNode = updated[0]?.kind === "section" ? updated[0].children[1] : null;
    expect(columnsNode?.kind).toBe("columns");
    if (columnsNode?.kind === "columns") {
      expect(columnsNode.count).toBe(3);
    }
    const removed = removeLayoutNode(updated, columns.id);
    expect(collectPlacedFieldIds(removed)).toEqual(
      new Set(["33333333-3333-4333-8333-333333333333"]),
    );
    if (removed[0]?.kind !== "section") {
      throw new Error("expected section");
    }
    expect(removed[0].children.map((node) => node.kind)).toEqual(["field", "group"]);
  });
});
