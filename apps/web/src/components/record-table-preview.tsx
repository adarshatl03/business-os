"use client";

import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  useReactTable,
} from "@tanstack/react-table";

type PreviewRow = {
  id: string;
  title: string;
};

const columnHelper = createColumnHelper<PreviewRow>();
const columns = [
  columnHelper.accessor("id", { header: "ID" }),
  columnHelper.accessor("title", { header: "Title" }),
];

const rows: PreviewRow[] = [
  { id: "syn-001", title: "Synthetic office chairs" },
  { id: "syn-002", title: "Synthetic monitor stand" },
];

export function RecordTablePreview() {
  "use no memo";
  // TanStack Table 8 returns a mutable instance. The compiler already skips this
  // component; the lint still reports the known-incompatible hook.
  // eslint-disable-next-line react-hooks/incompatible-library -- opted out with "use no memo"
  const table = useReactTable({
    data: rows,
    columns,
    getCoreRowModel: getCoreRowModel(),
  });

  return (
    <table className="w-full border-collapse text-left text-sm" aria-label="Synthetic record table">
      <thead>
        {table.getHeaderGroups().map((headerGroup) => (
          <tr key={headerGroup.id} className="border-b border-zinc-200">
            {headerGroup.headers.map((header) => (
              <th key={header.id} className="py-2 font-medium">
                {flexRender(header.column.columnDef.header, header.getContext())}
              </th>
            ))}
          </tr>
        ))}
      </thead>
      <tbody>
        {table.getRowModel().rows.map((row) => (
          <tr key={row.id} className="border-b border-zinc-100">
            {row.getVisibleCells().map((cell) => (
              <td key={cell.id} className="py-2">
                {flexRender(cell.column.columnDef.cell, cell.getContext())}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
