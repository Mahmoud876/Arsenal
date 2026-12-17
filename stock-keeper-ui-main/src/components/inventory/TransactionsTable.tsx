import { useQuery } from "@tanstack/react-query";
import { api, INVENTORY_REFRESH_MS } from "@/lib/api";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { History, TrendingDown, TrendingUp } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { format } from "date-fns";

export function TransactionsTable() {
  const { data: transactions, isLoading, isError } = useQuery({
    queryKey: ['transactions'],
    queryFn: () => api.getTransactions(50),
    refetchInterval: INVENTORY_REFRESH_MS,
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <History className="h-5 w-5" />
          Recent Transactions
        </CardTitle>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="text-center py-8 text-muted-foreground">Loading transactions...</div>
        ) : isError ? (
          <div role="alert" className="text-center py-8 text-destructive">Could not load transactions.</div>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Type</TableHead>
                <TableHead>User</TableHead>
                <TableHead>Item</TableHead>
                <TableHead>Quantity</TableHead>
                <TableHead>Note</TableHead>
                <TableHead>Date</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {transactions?.map((tx) => {
                const isReturn = tx.quantity > 0;
                return (
                  <TableRow key={tx.id}>
                    <TableCell>
                      <Badge variant={isReturn ? 'success' : 'destructive'} className="gap-1">
                        {isReturn ? (
                          <>
                            <TrendingUp className="h-3 w-3" />
                            Return
                          </>
                        ) : (
                          <>
                            <TrendingDown className="h-3 w-3" />
                            Take
                          </>
                        )}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-col">
                        <span className="font-medium">{tx.user_name}</span>
                        <span className="text-xs text-muted-foreground font-mono">#{tx.user_id}</span>
                      </div>
                    </TableCell>
                    <TableCell>
                      <div className="flex flex-col">
                        <span className="font-mono text-sm">{tx.sku}</span>
                        <span className="text-xs text-muted-foreground">{tx.type_name}</span>
                      </div>
                    </TableCell>
                    <TableCell>
                      <span className={isReturn ? 'text-success font-semibold' : 'text-destructive font-semibold'}>
                        {isReturn ? '+' : ''}{tx.quantity}
                      </span>
                    </TableCell>
                    <TableCell className="text-muted-foreground text-sm max-w-xs truncate">
                      {tx.note || '—'}
                    </TableCell>
                    <TableCell className="text-sm text-muted-foreground">
                      {format(new Date(tx.created_at), 'MMM dd, HH:mm')}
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
