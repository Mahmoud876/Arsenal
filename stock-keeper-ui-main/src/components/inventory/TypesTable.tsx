import { useQuery } from "@tanstack/react-query";
import { api, INVENTORY_REFRESH_MS } from "@/lib/api";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Layers } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmDeleteButton } from "./ConfirmDeleteButton";

function getStockStatus(quantity: number) {
  if (quantity === 0) return { label: 'Out of Stock', variant: 'destructive' as const };
  if (quantity < 10) return { label: 'Low Stock', variant: 'warning' as const };
  return { label: 'In Stock', variant: 'success' as const };
}

export function TypesTable() {
  const { data: types, isLoading, isError } = useQuery({
    queryKey: ['types'], queryFn: api.getTypes, refetchInterval: INVENTORY_REFRESH_MS,
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Layers className="h-5 w-5" />
          Stock by Type
        </CardTitle>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="text-center py-8 text-muted-foreground">Loading types...</div>
        ) : isError ? (
          <div role="alert" className="text-center py-8 text-destructive">Could not load stock.</div>
        ) : !types?.length ? (
          <div className="text-center py-8 text-muted-foreground">
            No types yet. Use "Add Type" to create one (e.g. Rifle).
          </div>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>ID</TableHead>
                <TableHead>Type</TableHead>
                <TableHead>In Armory</TableHead>
                <TableHead>Checked Out</TableHead>
                <TableHead>Total</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="w-12" />
              </TableRow>
            </TableHeader>
            <TableBody>
              {types.map((t) => {
                const status = getStockStatus(t.quantity);
                return (
                  <TableRow key={t.id}>
                    <TableCell className="font-mono text-sm">#{t.id}</TableCell>
                    <TableCell className="font-medium">{t.name}</TableCell>
                    <TableCell><span className="font-semibold">{t.quantity}</span></TableCell>
                    <TableCell>{t.total - t.quantity}</TableCell>
                    <TableCell>{t.total}</TableCell>
                    <TableCell><Badge variant={status.variant}>{status.label}</Badge></TableCell>
                    <TableCell>
                      <ConfirmDeleteButton
                        label={`Delete type ${t.name}`}
                        title={`Delete type "${t.name}"?`}
                        description="Only types with no items can be deleted."
                        onConfirm={() => api.deleteType(t.id)}
                        invalidate={['types']}
                      />
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  );
}
