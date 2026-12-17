import { useQuery } from "@tanstack/react-query";
import { api, auth, INVENTORY_REFRESH_MS } from "@/lib/api";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { StatsCard } from "@/components/inventory/StatsCard";
import { ItemsTable } from "@/components/inventory/ItemsTable";
import { UsersTable } from "@/components/inventory/UsersTable";
import { TransactionsTable } from "@/components/inventory/TransactionsTable";
import { TypesTable } from "@/components/inventory/TypesTable";
import { AddItemDialog } from "@/components/inventory/AddItemDialog";
import { AddTypeDialog } from "@/components/inventory/AddTypeDialog";
import { AddUserDialog } from "@/components/inventory/AddUserDialog";
import { TransactionDialog } from "@/components/inventory/TransactionDialog";
import { Package, Users, LogOut, Warehouse, ArrowRightLeft } from "lucide-react";

const Index = ({ showLogout = false }: { showLogout?: boolean }) => {
  const { data: items, isError: itemsError } = useQuery({
    queryKey: ['items'], queryFn: api.getItems, refetchInterval: INVENTORY_REFRESH_MS,
  });
  const { data: users, isError: usersError } = useQuery({ queryKey: ['users'], queryFn: api.getUsers });
  const itemsUnavailable = !items || itemsError;

  const totalItems = items?.length || 0;
  const inArmory = items?.filter((i) => i.status === 'in').length || 0;
  const checkedOut = totalItems - inArmory;
  const totalUsers = users?.length || 0;

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="border-b bg-card">
        <div className="container mx-auto px-6 py-4">
          <div className="flex items-center justify-between gap-4 flex-wrap">
            <div>
              <h1 className="text-2xl font-bold text-foreground">Inventory Management</h1>
              <p className="text-sm text-muted-foreground mt-1">Manage your inventory, users, and transactions</p>
            </div>
            <div className="flex gap-2">
              <AddUserDialog />
              <AddTypeDialog />
              <AddItemDialog />
              {showLogout && (
                <Button variant="ghost" className="gap-2" onClick={() => auth.logout()}>
                  <LogOut className="h-4 w-4" />
                  Log out
                </Button>
              )}
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="container mx-auto px-6 py-8">
        {/* Stats Overview */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          <StatsCard title="Total Items" value={itemsUnavailable ? '—' : totalItems} icon={Package} variant="default" />
          <StatsCard title="In Armory" value={itemsUnavailable ? '—' : inArmory} icon={Warehouse} variant="success" />
          <StatsCard title="Checked Out" value={itemsUnavailable ? '—' : checkedOut} icon={ArrowRightLeft} variant="warning" />
          <StatsCard title="Users" value={!users || usersError ? '—' : totalUsers} icon={Users} variant="default" />
        </div>

        {/* Tabs for different sections */}
        <Tabs defaultValue="stock" className="space-y-6">
          <div className="flex items-center justify-between">
            <TabsList>
              <TabsTrigger value="stock">Stock</TabsTrigger>
              <TabsTrigger value="items">Items</TabsTrigger>
              <TabsTrigger value="users">Users</TabsTrigger>
              <TabsTrigger value="transactions">Transactions</TabsTrigger>
            </TabsList>
            <div className="flex gap-2">
              <TransactionDialog type="take" />
              <TransactionDialog type="return" />
            </div>
          </div>

          <TabsContent value="stock" className="space-y-4">
            <TypesTable />
          </TabsContent>

          <TabsContent value="items" className="space-y-4">
            <ItemsTable />
          </TabsContent>

          <TabsContent value="users" className="space-y-4">
            <UsersTable />
          </TabsContent>

          <TabsContent value="transactions" className="space-y-4">
            <TransactionsTable />
          </TabsContent>
        </Tabs>
      </main>
    </div>
  );
};

export default Index;
