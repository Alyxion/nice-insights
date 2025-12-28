/**
 * ScreenCapture - A NiceGUI component for capturing and displaying screen content.
 *
 * Features:
 * - Screen capture via getDisplayMedia API
 * - Maintains aspect ratio while fitting container
 * - Click events with coordinate transformation
 * - Auto-refresh capability
 */
export default {
  template: `
    <div ref="container" class="screen-capture-container" :style="containerStyle">
      <style>
        .screen-capture-container {
          background: #1a1a2e;
        }
        .screen-capture-container .setup-prompt {
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          gap: 1rem;
          color: #9ca3af;
        }
        .screen-capture-container .setup-icon {
          font-size: 4rem;
        }
        .screen-capture-container .setup-text {
          font-size: 1.125rem;
        }
        .screen-capture-container .setup-button {
          padding: 0.75rem 1.5rem;
          background: #3b82f6;
          color: white;
          border: none;
          border-radius: 0.5rem;
          cursor: pointer;
          font-size: 1rem;
          transition: background 0.2s;
        }
        .screen-capture-container .setup-button:hover {
          background: #2563eb;
        }
        .screen-capture-container .loading {
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          gap: 1rem;
          color: #9ca3af;
        }
        .screen-capture-container .spinner {
          width: 3rem;
          height: 3rem;
          border: 3px solid #374151;
          border-top-color: #3b82f6;
          border-radius: 50%;
          animation: screen-capture-spin 1s linear infinite;
        }
        @keyframes screen-capture-spin {
          to { transform: rotate(360deg); }
        }
        .screen-capture-container .image-wrapper {
          display: flex;
          align-items: center;
          justify-content: center;
          width: 100%;
          height: 100%;
        }
        .screen-capture-container .image-wrapper img {
          user-select: none;
          -webkit-user-drag: none;
        }
      </style>
      <div v-if="!captureActive && !imageData" class="setup-prompt">
        <div class="setup-icon">🖥️</div>
        <div class="setup-text">{{ setupPromptText }}</div>
        <button @click="setupCapture" class="setup-button">{{ setupButtonText }}</button>
      </div>
      <div v-else-if="captureActive && !imageData" class="loading">
        <div class="spinner"></div>
        <div>Capturing...</div>
      </div>
      <div v-else class="image-wrapper" ref="imageWrapper">
        <img
          ref="image"
          :src="imageData"
          @click="handleClick"
          @contextmenu.prevent="handleRightClick"
          @wheel.prevent="handleScroll"
          @load="onImageLoad"
          :style="imageStyle"
          draggable="false"
        />
      </div>
    </div>
  `,

  props: {
    setupPromptText: { type: String, default: 'Screen Capture Required' },
    setupButtonText: { type: String, default: 'Setup Screen Capture' },
  },

  data() {
    return {
      stream: null,
      captureActive: false,
      imageData: null,
      imageWidth: 0,
      imageHeight: 0,
      containerWidth: 0,
      containerHeight: 0,
    };
  },

  computed: {
    containerStyle() {
      return {
        width: '100%',
        height: '100%',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        overflow: 'hidden',
        backgroundColor: '#1a1a2e',
      };
    },
    imageStyle() {
      // Calculate scale to fit container while maintaining aspect ratio
      if (!this.imageWidth || !this.imageHeight || !this.containerWidth || !this.containerHeight) {
        return { maxWidth: '100%', maxHeight: '100%', cursor: 'pointer' };
      }

      const scaleX = this.containerWidth / this.imageWidth;
      const scaleY = this.containerHeight / this.imageHeight;
      const scale = Math.min(scaleX, scaleY);

      const displayWidth = this.imageWidth * scale;
      const displayHeight = this.imageHeight * scale;

      return {
        width: `${displayWidth}px`,
        height: `${displayHeight}px`,
        cursor: 'pointer',
        objectFit: 'contain',
      };
    },
  },

  mounted() {
    this.updateContainerSize();
    this.resizeObserver = new ResizeObserver(() => this.updateContainerSize());
    this.resizeObserver.observe(this.$refs.container);
  },

  unmounted() {
    this.stopCapture();
    if (this.resizeObserver) {
      this.resizeObserver.disconnect();
    }
  },

  methods: {
    updateContainerSize() {
      if (this.$refs.container) {
        this.containerWidth = this.$refs.container.clientWidth;
        this.containerHeight = this.$refs.container.clientHeight;
      }
    },

    async setupCapture() {
      try {
        // Stop existing stream if any
        this.stopCapture();

        // Request screen capture permission
        this.stream = await navigator.mediaDevices.getDisplayMedia({
          video: {
            displaySurface: 'browser',
          },
          audio: false,
          preferCurrentTab: false,
          selfBrowserSurface: 'exclude',
          systemAudio: 'exclude',
        });

        // Handle stream end (user stops sharing)
        this.stream.getVideoTracks()[0].onended = () => {
          this.captureActive = false;
          this.stream = null;
          this.$emit('capture-stopped');
        };

        this.captureActive = true;
        this.$emit('capture-started');

        // Capture first frame
        await this.captureFrame();

        return { success: true };
      } catch (error) {
        this.captureActive = false;
        this.$emit('capture-error', { error: String(error) });
        return { success: false, error: String(error) };
      }
    },

    stopCapture() {
      if (this.stream) {
        this.stream.getTracks().forEach(track => track.stop());
        this.stream = null;
      }
      this.captureActive = false;
    },

    async captureFrame() {
      if (!this.stream || !this.stream.active) {
        return { success: false, error: 'No active capture stream' };
      }

      try {
        const video = document.createElement('video');
        video.srcObject = this.stream;
        video.muted = true;
        await video.play();

        // Wait for video to be ready
        await new Promise(resolve => {
          if (video.readyState >= 2) resolve();
          else video.onloadeddata = resolve;
        });

        // Capture frame to canvas
        const canvas = document.createElement('canvas');
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(video, 0, 0);

        // Store dimensions
        this.imageWidth = canvas.width;
        this.imageHeight = canvas.height;

        // Convert to data URL
        this.imageData = canvas.toDataURL('image/jpeg', 0.85);

        // Cleanup
        video.pause();
        video.srcObject = null;

        this.$emit('frame-captured', {
          width: this.imageWidth,
          height: this.imageHeight,
        });

        return {
          success: true,
          data: this.imageData,
          width: this.imageWidth,
          height: this.imageHeight,
        };
      } catch (error) {
        return { success: false, error: String(error) };
      }
    },

    onImageLoad() {
      // Update natural dimensions from loaded image
      if (this.$refs.image) {
        this.imageWidth = this.$refs.image.naturalWidth;
        this.imageHeight = this.$refs.image.naturalHeight;
      }
    },

    handleClick(event) {
      this._emitMouseEvent('image-click', event);
    },

    handleRightClick(event) {
      this._emitMouseEvent('image-right-click', event);
    },

    handleScroll(event) {
      if (!this.$refs.image || !this.imageWidth || !this.imageHeight) return;

      const rect = this.$refs.image.getBoundingClientRect();

      // Get scroll position relative to the displayed image
      const scrollX = event.clientX - rect.left;
      const scrollY = event.clientY - rect.top;

      // Scale to original image coordinates
      const scaleX = this.imageWidth / rect.width;
      const scaleY = this.imageHeight / rect.height;

      const imageX = scrollX * scaleX;
      const imageY = scrollY * scaleY;

      this.$emit('image-scroll', {
        imageX: Math.round(imageX),
        imageY: Math.round(imageY),
        imageWidth: this.imageWidth,
        imageHeight: this.imageHeight,
        deltaX: event.deltaX,
        deltaY: event.deltaY,
        deltaMode: event.deltaMode,  // 0=pixels, 1=lines, 2=pages
      });
    },

    _emitMouseEvent(eventName, event) {
      if (!this.$refs.image || !this.imageWidth || !this.imageHeight) return;

      const rect = this.$refs.image.getBoundingClientRect();

      // Get position relative to the displayed image
      const clickX = event.clientX - rect.left;
      const clickY = event.clientY - rect.top;

      // Scale to original image coordinates
      const scaleX = this.imageWidth / rect.width;
      const scaleY = this.imageHeight / rect.height;

      const imageX = clickX * scaleX;
      const imageY = clickY * scaleY;

      this.$emit(eventName, {
        imageX: Math.round(imageX),
        imageY: Math.round(imageY),
        imageWidth: this.imageWidth,
        imageHeight: this.imageHeight,
      });
    },

    setImage(dataUrl, width, height) {
      this.imageData = dataUrl;
      if (width) this.imageWidth = width;
      if (height) this.imageHeight = height;
    },

    getState() {
      return {
        captureActive: this.captureActive,
        hasImage: !!this.imageData,
        imageWidth: this.imageWidth,
        imageHeight: this.imageHeight,
      };
    },
  },
};
