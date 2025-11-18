import { createSlice, PayloadAction } from '@reduxjs/toolkit';

interface PipelineStep {
  id: string;
  name: string;
  type: string;
  config: any;
  position: { x: number; y: number };
}

interface PipelineState {
  currentPipeline: any | null;
  steps: PipelineStep[];
  selectedStep: string | null;
  isDirty: boolean;
}

const initialState: PipelineState = {
  currentPipeline: null,
  steps: [],
  selectedStep: null,
  isDirty: false,
};

const pipelineSlice = createSlice({
  name: 'pipeline',
  initialState,
  reducers: {
    setCurrentPipeline: (state, action: PayloadAction<any>) => {
      state.currentPipeline = action.payload;
      state.steps = action.payload?.steps || [];
      state.isDirty = false;
    },
    addStep: (state, action: PayloadAction<PipelineStep>) => {
      state.steps.push(action.payload);
      state.isDirty = true;
    },
    updateStep: (state, action: PayloadAction<{ id: string; updates: Partial<PipelineStep> }>) => {
      const index = state.steps.findIndex((s) => s.id === action.payload.id);
      if (index !== -1) {
        state.steps[index] = { ...state.steps[index], ...action.payload.updates };
        state.isDirty = true;
      }
    },
    removeStep: (state, action: PayloadAction<string>) => {
      state.steps = state.steps.filter((s) => s.id !== action.payload);
      state.isDirty = true;
    },
    setSelectedStep: (state, action: PayloadAction<string | null>) => {
      state.selectedStep = action.payload;
    },
    clearPipeline: (state) => {
      state.currentPipeline = null;
      state.steps = [];
      state.selectedStep = null;
      state.isDirty = false;
    },
    markSaved: (state) => {
      state.isDirty = false;
    },
  },
});

export const {
  setCurrentPipeline,
  addStep,
  updateStep,
  removeStep,
  setSelectedStep,
  clearPipeline,
  markSaved,
} = pipelineSlice.actions;

export default pipelineSlice.reducer;
