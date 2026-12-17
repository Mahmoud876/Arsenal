import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { printLabels } from "@/lib/labels";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Search, Package, Printer, QrCode } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmDeleteButton } from "./ConfirmDeleteButton";
import { useToast } from "@/hooks/use-toast";
import { format } from "date-fns";
import type { Item } from "@/types/inventory";

function formatCheckoutDuration(seconds: number) {
  const minutes = Math.floor(seconds / 60);
  if (minutes === 0) return "less than 1 min";
  const days = Math.floor(minutes / 1440);
  const hours = Math.floor(minutes / 60) % 24;
  const remainder = minutes % 60;
  return [days && `${days}d`, hours && `${hours}h`, remainder && `${remainder}m`].filter(Boolean).join(' ');
}

export function ItemsTable() {
  const [searchTerm, setSearchTerm] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const { toast } = useToast();
  const { data: items, isLoading, isError } = useQuery({ queryKey: ['items'], queryFn: api.getItems });

  const term = searchTerm.toLowerCase();
  const filteredItems = items?.filter(item =>
    item.serial_number.toLowerCase().includes(term) ||
    item.type_name.toLowerCase().includes(term) ||
    (item.holder_name ?? '').toLowerCase().includes(term)
  ) ?? [];

  const allSelected = filteredItems.length > 0 && filteredItems.every(i => selected.has(i.serial_number));
  const toggleAll = () =>
    setSelected(allSelected ? new Set() : new Set(filteredItems.map(i => i.serial_number)));
  const toggleOne = (serial: string) => {
    const next = new Set(selected);
    if (next.has(serial)) next.delete(serial); else next.add(serial);
    setSelected(next);
  };

  const print = async (list: Item[]) => {
    try {
      await printLabels(list);
    } catch (e) {
      toast({ title: "Could not open labels", description: (e as Error).message, variant: "destructive" });
    }
  };

  const selectedItems = items?.filter(i => selected.has(i.serial_number)) ?? [];

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-4 flex-wrap">
          <CardTitle className="flex items-center gap-2">
            <Package className="h-5 w-5" />
            Items Inventory
          </CardTitle>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              className="gap-2"
              disabled={isError || selectedItems.length === 0}
              onClick={() => print(selectedItems)}
            >
              <Printer className="h-4 w-4" />
              Print labels{selectedItems.length ? ` (${selectedItems.length})` : ''}
            </Button>
            <div className="relative w-64">
              <Search className="absolute left-2 top-2.5 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder="Search serial, type or holder..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-8"
              />
            </div>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="text-center py-8 text-muted-foreground">Loading items...</div>
        ) : isError ? (
          <div role="alert" className="text-center py-8 text-destructive">Could not load inventory items.</div>
        ) : !items?.length ? (
          <div className="text-center py-8 text-muted-foreground">
            No items yet. Create a type first, then use "Add Item".
          </div>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-10">
                  <Checkbox checked={allSelected} onCheckedChange={toggleAll} aria-label="Select all items" />
                </TableHead>
                <TableHead>Serial Number</TableHead>
                <TableHead>Type</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Held By</TableHead>
                <TableHead className="w-24 text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filteredItems.map((item) => (
                <TableRow key={item.serial_number}>
                  <TableCell>
                    <Checkbox
                      checked={selected.has(item.serial_number)}
                      onCheckedChange={() => toggleOne(item.serial_number)}
                      aria-label={`Select ${item.serial_number}`}
                    />
                  </TableCell>
                  <TableCell className="font-mono text-sm">{item.serial_number}</TableCell>
                  <TableCell className="font-medium">{item.type_name}</TableCell>
                  <TableCell>
                    {item.status === 'in'
                      ? <Badge variant="success">In armory</Badge>
                      : (
                        <div className="flex flex-col items-start gap-1">
                          <Badge variant={item.overdue ? 'destructive' : 'warning'}>
                            {item.overdue ? 'Overdue' : 'Checked out'}
                          </Badge>
                          {item.checked_out_seconds != null && (
                            <span className="text-xs text-muted-foreground">
                              Out for {formatCheckoutDuration(item.checked_out_seconds)}
                            </span>
                          )}
                          <span className="text-xs text-muted-foreground">
                            {item.due_at ? `Due ${format(new Date(item.due_at), 'MMM d, HH:mm')}` : 'No return deadline'}
                          </span>
                        </div>
                      )}
                  </TableCell>
                  <TableCell>
                    {item.holder_name ? (
                      <div className="flex flex-col">
                        <span>{item.holder_name}</span>
                        {item.taken_at && (
                          <span className="text-xs text-muted-foreground">
                            since {format(new Date(item.taken_at), 'MMM dd, HH:mm')}
                          </span>
                        )}
                      </div>
                    ) : <span className="text-muted-foreground">—</span>}
                  </TableCell>
                  <TableCell className="text-right">
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Print label for ${item.serial_number}`}
                      title="Print QR label"
                      onClick={() => print([item])}
                    >
                      <QrCode className="h-4 w-4 text-muted-foreground" />
                    </Button>
                    <ConfirmDeleteButton
                      label={`Delete ${item.serial_number}`}
                      title={`Delete item ${item.serial_number}?`}
                      description="Only items that are in the armory and have never been taken can be deleted."
                      onConfirm={() => api.deleteItem(item.serial_number)}
                      invalidate={['items', 'types']}
                    />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  );
}
