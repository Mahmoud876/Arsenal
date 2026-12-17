import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Users } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EditUserDialog } from "./EditUserDialog";
import { ConfirmDeleteButton } from "./ConfirmDeleteButton";

export function UsersTable() {
  const { data: users, isLoading, isError } = useQuery({ queryKey: ['users'], queryFn: api.getUsers });

  const getInitials = (name?: string | null, username?: string) => {
    if (name) {
      return name.split(' ').filter(Boolean).map(p => p[0]).join('').toUpperCase().slice(0, 2);
    }
    return username?.[0]?.toUpperCase() || 'U';
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Users className="h-5 w-5" />
          Users
        </CardTitle>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="text-center py-8 text-muted-foreground">Loading users...</div>
        ) : isError ? (
          <div role="alert" className="text-center py-8 text-destructive">Could not load users.</div>
        ) : !users?.length ? (
          <div className="text-center py-8 text-muted-foreground">No users yet. Use "Add User".</div>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>User</TableHead>
                <TableHead>Username</TableHead>
                <TableHead>Full Name</TableHead>
                <TableHead>Kiosk Face</TableHead>
                <TableHead className="w-24 text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {users.map((user) => (
                <TableRow key={user.id}>
                  <TableCell>
                    <Avatar>
                      <AvatarImage src={user.image_url ?? undefined} alt={user.username} />
                      <AvatarFallback className="bg-primary/10 text-primary">
                        {getInitials(user.full_name, user.username)}
                      </AvatarFallback>
                    </Avatar>
                  </TableCell>
                  <TableCell className="font-medium">{user.username}</TableCell>
                  <TableCell className="text-muted-foreground">{user.full_name || '—'}</TableCell>
                  <TableCell>
                    {user.has_face
                      ? <Badge variant="success">Registered</Badge>
                      : <Badge variant="warning">No face photo</Badge>}
                  </TableCell>
                  <TableCell className="text-right">
                    <EditUserDialog user={user} />
                    <ConfirmDeleteButton
                      label={`Delete ${user.username}`}
                      title={`Delete user ${user.username}?`}
                      description="Only users who hold no items and have no transaction history can be deleted."
                      onConfirm={() => api.deleteUser(user.id)}
                      invalidate={['users']}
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
