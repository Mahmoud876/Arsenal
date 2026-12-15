import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { ArrowDownCircle, ArrowUpCircle } from "lucide-react";
import { useToast } from "@/hooks/use-toast";

interface TransactionDialogProps {
  type: 'take' | 'return';
}

const EMPTY_FORM = { user_id: '', serial_number: '', note: '' };

export function TransactionDialog({ type }: TransactionDialogProps) {
  const [open, setOpen] = useState(false);
  const [formData, setFormData] = useState(EMPTY_FORM);
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const { data: users } = useQuery({ queryKey: ['users'], queryFn: api.getUsers });
  const { data: items } = useQuery({ queryKey: ['items'], queryFn: api.getItems });

  // Take: items in the armory. Return: items that are checked out.
  const available = items?.filter((i) => (type === 'take' ? i.status === 'in' : i.status === 'out')) ?? [];

  const mutation = useMutation({
    mutationFn: type === 'take' ? api.takeItem : api.returnItem,
    onSuccess: () => {
      ['types', 'items', 'transactions'].forEach((key) => queryClient.invalidateQueries({ queryKey: [key] }));
      toast({ title: `Item ${type === 'take' ? 'taken' : 'returned'} successfully` });
      setOpen(false);
      setFormData(EMPTY_FORM);
    },
    onError: (error: Error) => {
      toast({ title: "Error", description: error.message, variant: "destructive" });
    },
  });

  const onItemChange = (serial: string) => {
    // When returning, default the user to whoever holds the item.
    const item = items?.find((i) => i.serial_number === serial);
    const user_id = type === 'return' && item?.holder_user_id && !formData.user_id
      ? item.holder_user_id.toString()
      : formData.user_id;
    setFormData({ ...formData, serial_number: serial, user_id });
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    mutation.mutate({
      user_id: parseInt(formData.user_id),
      serial_number: formData.serial_number,
      note: formData.note || undefined,
    });
  };

  const Icon = type === 'take' ? ArrowDownCircle : ArrowUpCircle;
  const buttonVariant = type === 'take' ? 'destructive' : 'default';

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant={buttonVariant} className="gap-2">
          <Icon className="h-4 w-4" />
          {type === 'take' ? 'Take Item' : 'Return Item'}
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{type === 'take' ? 'Take' : 'Return'} Item</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <Label htmlFor="item">Item</Label>
            <Select value={formData.serial_number} onValueChange={onItemChange}>
              <SelectTrigger id="item">
                <SelectValue
                  placeholder={available.length
                    ? "Select item by serial number"
                    : type === 'take' ? "No items in the armory" : "No items are checked out"}
                />
              </SelectTrigger>
              <SelectContent>
                {available.map((item) => (
                  <SelectItem key={item.serial_number} value={item.serial_number}>
                    {item.serial_number} ({item.type_name})
                    {type === 'return' && item.holder_name ? ` - held by ${item.holder_name}` : ''}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label htmlFor="user">{type === 'take' ? 'Taken by' : 'Returned by'}</Label>
            <Select value={formData.user_id} onValueChange={(value) => setFormData({ ...formData, user_id: value })}>
              <SelectTrigger id="user">
                <SelectValue placeholder="Select user" />
              </SelectTrigger>
              <SelectContent>
                {users?.map((user) => (
                  <SelectItem key={user.id} value={user.id.toString()}>
                    {user.username} {user.full_name && `(${user.full_name})`}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div>
            <Label htmlFor="note">Note (optional)</Label>
            <Textarea
              id="note"
              value={formData.note}
              onChange={(e) => setFormData({ ...formData, note: e.target.value })}
              placeholder="Add a note..."
            />
          </div>
          <Button
            type="submit"
            className="w-full"
            disabled={mutation.isPending || !formData.user_id || !formData.serial_number}
          >
            {mutation.isPending ? 'Processing...' : `${type === 'take' ? 'Take' : 'Return'} Item`}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
