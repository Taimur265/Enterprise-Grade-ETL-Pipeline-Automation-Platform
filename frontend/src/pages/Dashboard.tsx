import React from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Grid, Card, CardContent, Typography, Box, Chip,
  LinearProgress, Paper
} from '@mui/material';
import {
  PlayArrow, CheckCircle, Error, Schedule,
  Storage, Speed, TrendingUp
} from '@mui/icons-material';
import { monitoringService } from '../services/api';

const Dashboard: React.FC = () => {
  const { data: summary, isLoading: summaryLoading } = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: () => monitoringService.dashboardSummary(),
    refetchInterval: 30000, // Refresh every 30 seconds
  });

  const { data: recentExecutions } = useQuery({
    queryKey: ['recent-executions'],
    queryFn: () => monitoringService.recentExecutions(10),
    refetchInterval: 10000,
  });

  const stats = summary?.data || {};

  const statCards = [
    {
      title: 'Total Pipelines',
      value: stats.total_pipelines || 0,
      icon: <Storage />,
      color: 'primary',
    },
    {
      title: 'Active Pipelines',
      value: stats.active_pipelines || 0,
      icon: <PlayArrow />,
      color: 'success',
    },
    {
      title: 'Executions (24h)',
      value: stats.executions_24h || 0,
      icon: <Schedule />,
      color: 'info',
    },
    {
      title: 'Success Rate',
      value: `${stats.success_rate || 0}%`,
      icon: <TrendingUp />,
      color: 'success',
    },
    {
      title: 'Currently Running',
      value: stats.running_count || 0,
      icon: <Speed />,
      color: 'warning',
    },
    {
      title: 'Failed (24h)',
      value: stats.failed_24h || 0,
      icon: <Error />,
      color: 'error',
    },
  ];

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed': return 'success';
      case 'running': return 'info';
      case 'failed': return 'error';
      case 'pending': return 'warning';
      default: return 'default';
    }
  };

  if (summaryLoading) {
    return <LinearProgress />;
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Dashboard
      </Typography>

      {/* Stats Cards */}
      <Grid container spacing={3} sx={{ mb: 4 }}>
        {statCards.map((stat, index) => (
          <Grid item xs={12} sm={6} md={4} lg={2} key={index}>
            <Card>
              <CardContent>
                <Box sx={{ display: 'flex', alignItems: 'center', mb: 1 }}>
                  <Box sx={{ color: `${stat.color}.main`, mr: 1 }}>
                    {stat.icon}
                  </Box>
                  <Typography variant="h6" color={`${stat.color}.main`}>
                    {stat.value}
                  </Typography>
                </Box>
                <Typography variant="body2" color="text.secondary">
                  {stat.title}
                </Typography>
              </CardContent>
            </Card>
          </Grid>
        ))}
      </Grid>

      {/* Recent Executions */}
      <Paper sx={{ p: 3 }}>
        <Typography variant="h6" gutterBottom>
          Recent Executions
        </Typography>
        {recentExecutions?.data?.map((execution: any) => (
          <Box
            key={execution.id}
            sx={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              py: 1.5,
              borderBottom: '1px solid',
              borderColor: 'divider',
            }}
          >
            <Box>
              <Typography variant="body2" fontWeight={500}>
                Pipeline {execution.pipeline_id.slice(0, 8)}...
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {execution.started_at ? new Date(execution.started_at).toLocaleString() : 'Pending'}
              </Typography>
            </Box>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
              <Typography variant="body2" color="text.secondary">
                {execution.records_processed?.toLocaleString()} records
              </Typography>
              <Chip
                label={execution.status}
                size="small"
                color={getStatusColor(execution.status) as any}
              />
              {execution.status === 'running' && (
                <Box sx={{ width: 100 }}>
                  <LinearProgress
                    variant="determinate"
                    value={execution.progress_percent || 0}
                  />
                </Box>
              )}
            </Box>
          </Box>
        ))}
      </Paper>
    </Box>
  );
};

export default Dashboard;
