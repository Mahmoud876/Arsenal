import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { UserPlus } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import { PhotoInput } from "./PhotoInput";

export function AddUserDialog() {
  const [open, setOpen] = useState(false);
  const [formData, setFormData] = useState({ username: '', full_name: '' });
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [formKey, setFormKey] = useState(0); // resets the photo picker
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const reset = () => {
    setFormData({ username: '', full_name: '' });
    setImageFile(null);
    setFormKey((k) => k + 1);
  };

  const mutation = useMutation({
    mutationFn: async () => {
      const user = await api.createUser({
        username: formData.username.trim(),
        full_name: formData.full_name.trim() || undefined,
      });
      if (!imageFile) return { photoError: null as string | null };
      try {
        await api.uploadUserImage(user.id, imageFile);
        return { photoError: null };
      } catch (e) {
        return { photoError: (e as Error).message };
      }
    },
    onSuccess: ({ photoError }) => {
      queryClient.invalidateQueries({ queryKey: ['users'] });
      if (photoError) {
        toast({
          title: "User created, but the photo was not accepted",
          description: `${photoError}. Use Edit on the Users tab to try another photo.`,
          variant: "destructive",
        });
      } else {
        toast({ title: "User created successfully" });
      }
      setOpen(false);
      reset();
    },
    onError: (error: Error) => {
      toast({ title: "Error", description: error.message, variant: "destructive" });
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    mutation.mutate();
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="outline" className="gap-2">
          <UserPlus className="h-4 w-4" />
          Add User
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add New User</DialogTitle>
        </DialogHeader>
        <form key={formKey} onSubmit={handleSubmit} className="space-y-4">
          <div>
            <Label htmlFor="username">Username</Label>
            <Input
              id="username"
              value={formData.username}
              onChange={(e) => setFormData({ ...formData, username: e.target.value })}
              required
            />
          </div>
          <div>
            <Label htmlFor="full_name">Full Name</Label>
            <Input
              id="full_name"
              value={formData.full_name}
              onChange={(e) => setFormData({ ...formData, full_name: e.target.value })}
            />
          </div>
          <PhotoInput id="photo" label="Face photo (needed for the kiosk)" onChange={setImageFile} />
          <Button type="submit" className="w-full" disabled={mutation.isPending || !formData.username.trim()}>
            {mutation.isPending ? (imageFile ? 'Creating and checking face...' : 'Creating...') : 'Create User'}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
