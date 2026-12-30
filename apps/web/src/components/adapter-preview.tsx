"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";

import { Button, Checkbox, Select, TextField } from "@/components/ui/form-controls";

const previewSchema = z.object({
  title: z.string().min(3, "Enter at least 3 characters."),
  category: z.string().min(1, "Choose a category."),
  confirmed: z.boolean().refine((value) => value, "Confirm the synthetic preview."),
});

type PreviewValues = z.infer<typeof previewSchema>;

export function AdapterPreview() {
  const form = useForm<PreviewValues>({
    resolver: zodResolver(previewSchema),
    defaultValues: { title: "", category: "", confirmed: false },
  });
  const values = useWatch({ control: form.control });

  return (
    <div className="flex flex-col gap-6">
      <form
        className="flex flex-col gap-4"
        aria-label="Adapter preview"
        onSubmit={form.handleSubmit(() => undefined)}
        noValidate
      >
        <TextField
          label="Example field"
          placeholder="Synthetic preview only"
          error={form.formState.errors.title?.message}
          {...form.register("title")}
        />
        <Select
          label="Category"
          placeholder="Select a category"
          error={form.formState.errors.category?.message}
          options={[
            { value: "office", label: "Office supplies" },
            { value: "equipment", label: "Equipment" },
          ]}
          {...form.register("category")}
        />
        <Checkbox
          label="This is a synthetic preview"
          error={form.formState.errors.confirmed?.message}
          {...form.register("confirmed")}
        />
        <Button type="submit">Preview control</Button>
      </form>
      <dl className="grid grid-cols-2 gap-2 text-sm">
        <dt className="font-medium">Title</dt>
        <dd>{values.title || "—"}</dd>
        <dt className="font-medium">Category</dt>
        <dd>{values.category || "—"}</dd>
        <dt className="font-medium">Confirmed</dt>
        <dd>{values.confirmed ? "yes" : "no"}</dd>
      </dl>
    </div>
  );
}
