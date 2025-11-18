import React from 'react';
import { useParams } from 'react-router-dom';
import { Box, Typography } from '@mui/material';

const PipelineDetail: React.FC = () => {
  const { id } = useParams();
  return (
    <Box>
      <Typography variant="h4">Pipeline Details</Typography>
      <Typography>Pipeline ID: {id}</Typography>
    </Box>
  );
};

export default PipelineDetail;
