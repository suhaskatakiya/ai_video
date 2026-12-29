import { Package, Plus } from "lucide-react";

import { EmptyState } from "@/components/layout/EmptyState";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

export default function ProductsPage() {
  return (
    <div className="animate-fade-up space-y-8">
      <PageHeader
        title="Products"
        badge="Phase 3"
        description="Manage your e-commerce and homeware catalog with verified product facts and prohibited claim guardrails used to ground creative copy."
        actions={
          <Button disabled>
            <Plus className="h-4 w-4" />
            Add product (Phase 3)
          </Button>
        }
      />

      <EmptyState
        icon={Package}
        plannedPhase="Phase 3"
        title="No products connected yet"
        description="Once PostgreSQL persistence and the Products API module are activated, you will register SKUs, verified material/feature facts, and linked product demo clips here."
        note="Honest empty state: sample products are intentionally omitted so demo records are never mistaken for live brand data."
      />

      <Card>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="pl-6">Product</TableHead>
              <TableHead>SKU</TableHead>
              <TableHead>Verified Facts</TableHead>
              <TableHead>Demo Clips</TableHead>
              <TableHead className="pr-6 text-right">Status</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            <TableRow>
              <TableCell colSpan={5} className="py-10 text-center text-sm text-muted-foreground">
                0 products in workspace
              </TableCell>
            </TableRow>
          </TableBody>
        </Table>
      </Card>
    </div>
  );
}
