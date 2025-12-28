/**
 * InsightsComponent - Vue component for browser-side capture.
 *
 * This component:
 * - Intercepts console.log/warn/error in the browser
 * - Watches for navigation events (SPA routing)
 * - Provides screenshot capability via html2canvas
 * - Communicates with Python via events
 */
export default {
  template: '<div style="display:none"></div>',

  data() {
    return {
      _originalConsole: null,
      _lastPath: null,
      _navInterval: null,
      _screenshotLibLoaded: false,
    };
  },

  mounted() {
    this.interceptConsole();
    this.watchNavigation();
    this.preloadScreenshotLib();
  },

  unmounted() {
    this.restoreConsole();
    this.stopWatchingNavigation();
  },

  methods: {
    /**
     * Intercept console methods to capture logs.
     */
    interceptConsole() {
      // Store original methods
      this._originalConsole = {
        log: console.log.bind(console),
        warn: console.warn.bind(console),
        error: console.error.bind(console),
        info: console.info.bind(console),
        debug: console.debug.bind(console),
      };

      // Intercept each level
      ['log', 'warn', 'error', 'info', 'debug'].forEach((level) => {
        console[level] = (...args) => {
          // Call original
          this._originalConsole[level](...args);

          // Convert args to strings safely
          const message = args
            .map((arg) => {
              if (arg === null) return 'null';
              if (arg === undefined) return 'undefined';
              if (typeof arg === 'object') {
                try {
                  return JSON.stringify(arg);
                } catch {
                  return String(arg);
                }
              }
              return String(arg);
            })
            .join(' ');

          // Emit to Python
          this.$emit('console_log', {
            level,
            message,
            timestamp: new Date().toISOString(),
          });
        };
      });
    },

    /**
     * Restore original console methods.
     */
    restoreConsole() {
      if (this._originalConsole) {
        Object.assign(console, this._originalConsole);
      }
    },

    /**
     * Watch for URL changes (SPA navigation).
     */
    watchNavigation() {
      this._lastPath = window.location.pathname + window.location.hash;

      const checkPath = () => {
        const currentPath = window.location.pathname + window.location.hash;
        if (currentPath !== this._lastPath) {
          this._lastPath = currentPath;
          this.$emit('navigation', {
            path: window.location.pathname,
            hash: window.location.hash,
            fullPath: currentPath,
          });
        }
      };

      // Poll for changes (handles pushState which doesn't fire events)
      this._navInterval = setInterval(checkPath, 100);

      // Also listen to popstate for back/forward
      window.addEventListener('popstate', checkPath);
    },

    /**
     * Stop watching for navigation.
     */
    stopWatchingNavigation() {
      if (this._navInterval) {
        clearInterval(this._navInterval);
        this._navInterval = null;
      }
    },

    /**
     * Preload screenshot library for faster captures.
     * Uses vendored modern-screenshot which has better CSS support.
     */
    async preloadScreenshotLib() {
      if (window.modernScreenshot) {
        this._screenshotLibLoaded = true;
        return;
      }

      try {
        // Use vendored modern-screenshot (no external CDN dependency)
        const module = await import('/_insights/vendor/modern-screenshot.js');
        window.modernScreenshot = module;
        this._screenshotLibLoaded = true;
      } catch (error) {
        console.error('Failed to load modern-screenshot:', error);
      }
    },

    /**
     * Capture a screenshot of the current page.
     * @param {string} format - 'jpeg' or 'png'
     * @param {number} quality - JPEG quality (0-1)
     */
    async captureScreenshot(format = 'jpeg', quality = 0.8) {
      try {
        // Ensure screenshot library is loaded
        if (!window.modernScreenshot) {
          await this.preloadScreenshotLib();
        }

        if (!window.modernScreenshot) {
          this.$emit('screenshot_error', {
            error: 'Screenshot library not available',
          });
          return;
        }

        const mimeType = format === 'png' ? 'image/png' : 'image/jpeg';
        const dataUrl = await window.modernScreenshot.domToDataUrl(document.body, {
          type: mimeType,
          quality: quality,
        });

        this.$emit('screenshot_ready', {
          data: dataUrl,
          format,
          width: document.body.scrollWidth,
          height: document.body.scrollHeight,
        });
      } catch (error) {
        this.$emit('screenshot_error', {
          error: String(error),
        });
      }
    },

    /**
     * Get current page state information.
     */
    getPageInfo() {
      return {
        url: window.location.href,
        path: window.location.pathname,
        hash: window.location.hash,
        title: document.title,
        viewport: {
          width: window.innerWidth,
          height: window.innerHeight,
        },
        scroll: {
          x: window.scrollX,
          y: window.scrollY,
        },
      };
    },

    /**
     * Scroll to a specific position.
     * @param {number} x - X position
     * @param {number} y - Y position
     */
    scrollTo(x, y) {
      window.scrollTo(x, y);
    },

    /**
     * Execute arbitrary JavaScript and return the result.
     * @param {string} code - JavaScript code to execute
     */
    async executeJs(code) {
      try {
        // eslint-disable-next-line no-eval
        const result = await eval(code);
        this.$emit('js_result', {
          success: true,
          result: result !== undefined ? String(result) : undefined,
        });
      } catch (error) {
        this.$emit('js_result', {
          success: false,
          error: String(error),
        });
      }
    },
  },
};
