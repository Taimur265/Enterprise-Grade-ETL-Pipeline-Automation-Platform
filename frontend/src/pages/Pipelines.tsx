import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import {
  Box, Button, Card, CardContent, Typography, Chip,
  IconButton, Menu, MenuItem, TextField, InputAdornment,
  Dialog, DialogTitle, DialogContent, DialogActions,
  Grid, LinearProgress
} from '@mui/material';
import {
  Add, MoreVert, Search, PlayArrow, Edit, Delete,
  ContentCopy, Schedule
} from '@mui/icons-material';
import { pipelineService } from '../services/api';

const Pipelines: React.FC = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null);
  const [selectedPipeline, setSelectedPipeline] = useState<any>(null);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);

  const { data: pipelines, isLoading } = useQuery({
    queryKey: ['pipelines', search],
    queryFn: () => pipelineService.list({ search }),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => pipelineService.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pipelines'] });
      setDeleteDialogOpen(false);
    },
  });

  const runMutation = useMutation({
    mutationFn: (id: string) => pipelineService.run(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pipelines'] });
    },
  });

  const handleMenuOpen = (event: React.MouseEvent<HTMLElement>, pipeline: any) => {
    setAnchorEl(event.currentTarget);
    setSelectedPipeline(pipeline);
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'active': return 'success';
      case 'inactive': return 'default';
      case 'draft': return 'warning';
      default: return 'default';
    }
  };

  if (isLoading) {
    return <LinearProgress />;
  }

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 3 }}>
        <Typography variant="h4">Pipelines</Typography>
        <Button
          variant="contained"
          startIcon={<Add />}
          onClick={() => navigate('/pipelines/new')}
        >
          New Pipeline
        </Button>
      </Box>

      <TextField
        fullWidth
        placeholder="Search pipelines..."
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        sx={{ mb: 3 }}
        InputProps={{
          startAdornment: (
            <InputAdornment position="start">
              <Search />
            </InputAdornment>
          ),
        }}
      />

      <Grid container spacing={3}>
        {pipelines?.data?.items?.map((pipeline: any) => (
          <Grid item xs={12} md={6} lg={4} key={pipeline.id}>
            <Card>
              <CardContent>
                <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 2 }}>
                  <Typography variant="h6" noWrap sx={{ maxWidth: '70%' }}>
                    {pipeline.name}
                  </Typography>
                  <IconButton
                    size="small"
                    onClick={(e) => handleMenuOpen(e, pipeline)}
                  >
                    <MoreVert />
                  </IconButton>
                </Box>

                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{ mb: 2, minHeight: 40 }}
                >
                  {pipeline.description || 'No description'}
                </Typography>

                <Box sx={{ display: 'flex', gap: 1, mb: 2 }}>
                  <Chip
                    label={pipeline.status}
                    size="small"
                    color={getStatusColor(pipeline.status) as any}
                  />
                  <Chip
                    label={`v${pipeline.version}`}
                    size="small"
                    variant="outlined"
                  />
                </Box>

                <Typography variant="caption" color="text.secondary">
                  Last run: {pipeline.last_run_at
                    ? new Date(pipeline.last_run_at).toLocaleString()
                    : 'Never'}
                </Typography>
              </CardContent>
            </Card>
          </Grid>
        ))}
      </Grid>

      {/* Actions Menu */}
      <Menu
        anchorEl={anchorEl}
        open={Boolean(anchorEl)}
        onClose={() => setAnchorEl(null)}
      >
        <MenuItem onClick={() => {
          runMutation.mutate(selectedPipeline?.id);
          setAnchorEl(null);
        }}>
          <PlayArrow sx={{ mr: 1 }} /> Run
        </MenuItem>
        <MenuItem onClick={() => {
          navigate(`/pipelines/${selectedPipeline?.id}/design`);
          setAnchorEl(null);
        }}>
          <Edit sx={{ mr: 1 }} /> Edit
        </MenuItem>
        <MenuItem onClick={() => {
          navigate(`/pipelines/${selectedPipeline?.id}`);
          setAnchorEl(null);
        }}>
          <Schedule sx={{ mr: 1 }} /> Details
        </MenuItem>
        <MenuItem onClick={() => setAnchorEl(null)}>
          <ContentCopy sx={{ mr: 1 }} /> Clone
        </MenuItem>
        <MenuItem onClick={() => {
          setDeleteDialogOpen(true);
          setAnchorEl(null);
        }}>
          <Delete sx={{ mr: 1 }} /> Delete
        </MenuItem>
      </Menu>

      {/* Delete Confirmation */}
      <Dialog open={deleteDialogOpen} onClose={() => setDeleteDialogOpen(false)}>
        <DialogTitle>Delete Pipeline</DialogTitle>
        <DialogContent>
          Are you sure you want to delete "{selectedPipeline?.name}"? This action cannot be undone.
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDeleteDialogOpen(false)}>Cancel</Button>
          <Button
            color="error"
            onClick={() => deleteMutation.mutate(selectedPipeline?.id)}
          >
            Delete
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default Pipelines;
