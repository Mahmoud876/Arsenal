import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Plus } from "lucide-react";
import { useToast } from "@/hooks/use-toast";

const EMPTY_FORM = { serial_number: '', type_id: '' };

export function AddItemDialog() {
  const [open, setOpen] = useState(false);
  const [formData, setFormData] = useState(EMPTY_FORM);
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const { data: types } = useQuery({ queryKey: ['types'], queryFn: api.getTypes });

  const mutation = useMutation({
    mutationFn: api.createItem,
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['items'] });
      queryClient.invalidateQueries({ queryKey: ['types'] });
      toast({
        title: "Item created successfully",
        description: `${res.type_name} stock is now ${res.new_type_quantity}`,
      });
      setOpen(false);
      setFormData(EMPTY_FORM);
    },
    onError: (error: Error) => {
      toast({ title: "Error", description: error.message, variant: "destructive" });
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    mutation.mutate({
      serial_number: formData.serial_number.trim(),
      type_id: parseInt(formData.type_id),
    });
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button className="gap-2">
          <Plus className="h-4 w-4" />
          Add Item
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add New Item</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <Label htmlFor="serial">Serial Number</Label>
            <Input
              id="serial"
              value={formData.serial_number}
              onChange={(e) => setFormData({ ...formData, serial_number: e.target.value })}
              placeholder="e.g. SN-001"
              required
            />
          </div>
          <div>
            <Label htmlFor="type">Type</Label>
            <Select value={formData.type_id} onValueChange={(value) => setFormData({ ...formData, type_id: value })}>
              <SelectTrigger id="type">
                <SelectValue placeholder={types?.length ? "Select type" : "No types yet: add one first"} />
              </SelectTrigger>
              <SelectContent>
                {types?.map((t) => (
                  <SelectItem key={t.id} value={t.id.toString()}>
                    {t.name} (stock: {t.quantity})
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <p className="text-xs text-muted-foreground mt-1">Adding an item increases its type's stock by 1.</p>
          </div>
          <Button
            type="submit"
            className="w-full"
            disabled={mutation.isPending || !formData.serial_number.trim() || !formData.type_id}
          >
            {mutation.isPending ? 'Creating...' : 'Create Item'}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
