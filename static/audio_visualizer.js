/**
 * audio_visualizer.js - Real-time Glowing Voice Orb & Waveform Visualizer
 * 
 * Draws dynamic canvas audio waves that smoothly adapt based on
 * conversation state (listening, speaking, interrupted, recovering).
 */

class AudioOrbVisualizer {
    constructor(canvasId) {
        this.canvas = document.getElementById(canvasId);
        if (!this.canvas) return;
        this.ctx = this.canvas.getContext('2d');
        this.width = this.canvas.width = 240;
        this.height = this.canvas.height = 240;
        this.centerX = this.width / 2;
        this.centerY = this.height / 2;
        this.baseRadius = 55;
        this.phase = 0;
        this.burstRadius = 0;
        this.burstOpacity = 0;

        this.animate = this.animate.bind(this);
        requestAnimationFrame(this.animate);
    }

    triggerBargeInFlash() {
        this.burstRadius = this.baseRadius;
        this.burstOpacity = 1.0;
    }

    animate() {
        requestAnimationFrame(this.animate);
        this.ctx.clearRect(0, 0, this.width, this.height);

        const state = window.voiceApp ? window.voiceApp.state : 'idle';
        this.phase += 0.04;

        // Color theme based on state
        let primaryColor, secondaryColor, waveAmp;

        switch (state) {
            case 'listening':
                primaryColor = 'rgba(63, 132, 255, ';
                secondaryColor = 'rgba(102, 190, 255, ';
                waveAmp = 12;
                break;
            case 'speaking':
                primaryColor = 'rgba(255, 74, 98, ';
                secondaryColor = 'rgba(255, 130, 151, ';
                waveAmp = 18;
                break;
            case 'interrupted':
                primaryColor = 'rgba(255, 54, 78, ';
                secondaryColor = 'rgba(255, 112, 132, ';
                waveAmp = 24;
                break;
            case 'recovering':
                primaryColor = 'rgba(73, 126, 255, ';
                secondaryColor = 'rgba(123, 169, 255, ';
                waveAmp = 8;
                break;
            default: // idle
                primaryColor = 'rgba(59, 112, 239, ';
                secondaryColor = 'rgba(107, 145, 255, ';
                waveAmp = 4;
                break;
        }

        // Draw Barge-In Burst Shockwave if triggered
        if (this.burstOpacity > 0.01) {
            this.ctx.beginPath();
            this.ctx.arc(this.centerX, this.centerY, this.burstRadius, 0, Math.PI * 2);
            this.ctx.strokeStyle = `rgba(255, 54, 78, ${this.burstOpacity})`;
            this.ctx.lineWidth = 3;
            this.ctx.stroke();

            this.burstRadius += 3;
            this.burstOpacity *= 0.92;
        }

        // Ambient outer glow
        const glowGrad = this.ctx.createRadialGradient(
            this.centerX, this.centerY, this.baseRadius * 0.4,
            this.centerX, this.centerY, this.baseRadius * 1.8
        );
        glowGrad.addColorStop(0, primaryColor + '0.45)');
        glowGrad.addColorStop(0.7, secondaryColor + '0.15)');
        glowGrad.addColorStop(1, 'rgba(0,0,0,0)');

        this.ctx.fillStyle = glowGrad;
        this.ctx.beginPath();
        this.ctx.arc(this.centerX, this.centerY, this.baseRadius * 1.8, 0, Math.PI * 2);
        this.ctx.fill();

        // Pulsing wavy orb rings
        const numPoints = 64;
        for (let ring = 0; ring < 3; ring++) {
            this.ctx.beginPath();
            const ringOffset = ring * 0.8;
            const currentAmp = waveAmp * (1 - ring * 0.25);

            for (let i = 0; i <= numPoints; i++) {
                const angle = (i / numPoints) * Math.PI * 2;
                const wave = Math.sin(angle * 4 + this.phase + ringOffset) * Math.cos(angle * 2 - this.phase);
                const r = this.baseRadius + wave * currentAmp - (ring * 8);
                const x = this.centerX + Math.cos(angle) * r;
                const y = this.centerY + Math.sin(angle) * r;

                if (i === 0) {
                    this.ctx.moveTo(x, y);
                } else {
                    this.ctx.lineTo(x, y);
                }
            }
            this.ctx.closePath();

            const strokeAlpha = (0.7 - ring * 0.2).toFixed(2);
            this.ctx.strokeStyle = primaryColor + strokeAlpha + ')';
            this.ctx.lineWidth = ring === 0 ? 2.5 : 1.5;
            this.ctx.stroke();

            if (ring === 0) {
                const fillGrad = this.ctx.createRadialGradient(
                    this.centerX, this.centerY, 10,
                    this.centerX, this.centerY, this.baseRadius
                );
                fillGrad.addColorStop(0, secondaryColor + '0.6)');
                fillGrad.addColorStop(1, primaryColor + '0.25)');
                this.ctx.fillStyle = fillGrad;
                this.ctx.fill();
            }
        }
    }
}

document.addEventListener('DOMContentLoaded', () => {
    window.orbVisualizer = new AudioOrbVisualizer('orb-canvas');
});
